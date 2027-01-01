"""A yt-dlp plugin: when a site blocks this machine, the file comes through Suprsonic instead.

yt-dlp works as before. Only when YouTube, TikTok, Instagram, Facebook, X or Vimeo refuses it ("Sign in to confirm
you're not a bot", a blocked address, a login page, a file that answers 403), the plugin asks Suprsonic's API
(https://suprsonic.ai) for the same video and hands yt-dlp the finished file, with the title, uploader and dates yt-dlp
could still read itself. The quality is the one your own -f and -S ask for. A video that does not arrive costs nothing.
A run that saves only captions (--skip-download with --write-subs or --write-auto-subs) gets those of a YouTube video or a
TikTok the same way.

The API key is read from SUPRSONIC_API_KEY, from --extractor-args "suprsonic:api_key=...", or from the file a sign-in left
on this machine. In a terminal without one, the plugin shows a link that makes one and goes on with the download once it is
allowed. See the README for the other settings (mode, captions, quality, max_credits), which are read the same two ways.
"""

import json
import os
import re
import sys
import time
import urllib.parse
import webbrowser
from collections import ChainMap

from yt_dlp.downloader import PROTOCOL_MAP
from yt_dlp.downloader.http import HttpFD
from yt_dlp.extractor import import_extractors
from yt_dlp.extractor.facebook import FacebookIE
from yt_dlp.extractor.instagram import InstagramIE
from yt_dlp.extractor.tiktok import TikTokIE
from yt_dlp.extractor.twitter import TwitterIE
from yt_dlp.extractor.vimeo import VimeoIE
from yt_dlp.extractor.youtube import YoutubeIE
from yt_dlp.globals import plugin_ies_overrides
from yt_dlp.networking import Request
from yt_dlp.networking.exceptions import HTTPError
from yt_dlp.utils import (
    DownloadCancelled,
    ExtractorError,
    UserNotLive,
    determine_protocol,
    float_or_none,
    int_or_none,
    traverse_obj,
    url_or_none,
)

__version__ = '0.3.5'

API = 'https://suprsonic.ai/v1/video/download'
DETAILS_API = 'https://suprsonic.ai/v1/video/info'
KEY_PAGE = 'https://suprsonic.ai/get-api-key?utm_source={}&utm_medium=plugin'
SIGN_IN_API = 'https://suprsonic.ai/v1/oauth/device'
ACCOUNT_API = 'https://suprsonic.ai/v1/account'
AUDIO = 'm4a'
CAPTIONS = 'captions'
CREDITS = {'mp4': 3, AUDIO: 2, CAPTIONS: 1}
# The language spoken in a video, as the API is asked for it.
SPOKEN = 'original'
LANGUAGE = re.compile(r'[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*')
# The name those captions are listed under before anyone has asked for them: which language it is, is not known yet ("und"),
# and "-orig" is how yt-dlp marks what was spoken.
NOT_READ_YET = 'und-orig'
# What the API can be asked for, and the height each stands for when the user's own format choice is read.
QUALITIES = {'360': 360, '480': 480, '720': 720, '1080': 1080, 'best': 2160}
# How long one run waits for a file to be made ("processing" meanwhile); a later run goes on with the same one.
LONGEST_WAIT = 20 * 60
# How long a new account's first run waits for its email address to be confirmed, which is what its free credits wait for.
CONFIRMED_WITHIN = 15 * 60
# The API holds a request open while it makes the file and answers within 90 seconds. yt-dlp's own patience with a silent
# host is 20 seconds, which would hang up on every video that takes longer.
ANSWERS_WITHIN = 150
# A video's length is asked for on its own before the video is (see _suprsonic_length). A program that asks for it waits for
# the answer, and some give up after 30 seconds. One that reads a whole channel goes on without after this many.
LENGTH_WITHIN, LENGTHS_A_RUN = 25, 50

# yt-dlp fills its list of sites on first use, and puts a copy of that list in its place whenever a thread loads plugins.
# Downloads that start together could so be left with a copy made before the list was filled. Filled here, it never is.
import_extractors()


class Unreachable(Exception):
    """The API gave no usable answer. A program that runs yt-dlp reads why in `reason` (no_key, no_credits, limit,
    failed) and, where a page settles it, that page in `link`: yt-dlp keeps this error as its DownloadError's exc_info."""

    def __init__(self, message, reason='failed', link=None):
        super().__init__(message)
        self.reason, self.link = reason, link


def key_file():
    """Where a sign-in keeps the key of this machine (`suprsonic login`, or yt-dlp in a terminal): one file for all of
    Suprsonic's tools."""
    return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'suprsonic', 'key')


def saved_key():
    try:
        with open(key_file(), encoding='utf-8') as file:
            return file.read().strip()
    except (OSError, ValueError):
        return ''


def save_key(key):
    """Kept for its owner alone, and put in place whole: another run may read it at this moment."""
    path = key_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with os.fdopen(os.open(f'{path}.{os.getpid()}', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as file:
        file.write(key + '\n')
    os.replace(f'{path}.{os.getpid()}', path)
    return path


def at_a_terminal():
    """Whether a person started this and reads it now."""
    return not os.getenv('CI') and all(stream is not None and stream.isatty() for stream in (sys.stdin, sys.stderr))


def open_in_browser(link):
    """Whether a browser on this machine took the link. Over SSH the person's own browser is on another machine, and a
    Linux machine without a screen has none to show it in."""
    if os.getenv('SSH_CONNECTION') or os.getenv('SSH_TTY') or (
            sys.platform.startswith('linux') and not (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY'))):
        return False
    try:
        return webbrowser.open(link)
    except Exception:
        return False


def confirm_step(free):
    """What a new account that signed up by email does before its free credits are there, from what /v1/account says of
    them (`welcome_credits`). Empty when nothing is left to do. Its address is shown to the person at the terminal alone."""
    if free.get('status') == 'held':
        return f'Your email is confirmed. Your {free.get("credits") or 25} free credits arrive tomorrow (UTC).'
    if free.get('status') != 'confirm_email':
        return ''
    to = f' to {free["email"]}' if free.get('email') and sys.stdout is not None and sys.stdout.isatty() else ''
    return (f'Your {free.get("credits") or 25} free credits arrive once you click the link in our email'
            f'{to}: "Confirm your email", from support@suprsonic.ai. It can be in your spam or junk folder.\n'
            f'Not there? Send it again from {free.get("action_url") or "https://suprsonic.ai/app/api"}')


def wait_for_free_credits(ydl, key, say):
    """An account made with an email address a moment ago has no credits until its address is confirmed, and the download
    this sign-in was for would be refused. So it is told which email to open, and the download goes on once they are there."""
    told, until = '', time.monotonic() + CONFIRMED_WITHIN
    while time.monotonic() < until:
        try:
            account = json.loads(ydl.urlopen(Request(ACCOUNT_API, headers={'Authorization': f'Bearer {key}'})).read())['data']
            free = account.get('welcome_credits') or {}
        except Exception:
            if not told:  # the download itself says what is missing
                return
        else:
            step = '' if account.get('credits') or account.get('balance_usd') else confirm_step(free)
            if not step or free['status'] != 'confirm_email':
                if step or (told and account.get('credits')):
                    say(step or f'{account["credits"]} credits are there')
                return
            if not told:
                told = step
                say(f'{step}\nThis goes on by itself after that, for {CONFIRMED_WITHIN // 60} minutes at most.')
        time.sleep(10)


def public_credit_link(offer, program):
    """Keep the pack choice, but let whoever opens the link sign into their own account."""
    if not (offer.get('kind') == 'credit_pack' and offer.get('recurring') is False and offer.get('id')):
        return 'https://suprsonic.ai/plans'
    return 'https://suprsonic.ai/get-api-key?' + urllib.parse.urlencode({
        'buy_pack': offer['id'], 'utm_source': program, 'utm_medium': 'cli'})


def list_hint(wanted):
    audio = ' --audio' if wanted == AUDIO else ''
    return f'Check a whole list for free with "uvx yt-dlp-suprsonic -a links.txt --download-archive saved.txt{audio}".'


def public_refusal(error, program):
    """An exception can end up in CI, a CSV or a server response. Keep only the public offer fields."""
    if not error.get('payment_url') and error.get('status') != 402:
        return error
    lead = next((o for o in error.get('offers') or [] if isinstance(o, dict)
                 and o.get('url') and o['url'] == error.get('payment_url')), {})
    link = public_credit_link(lead, program)
    offer = {k: lead[k] for k in ('kind', 'credits', 'price_usd', 'recurring') if k in lead}
    return {'status': error.get('status'), 'payment_url': link,
            'detail': 'Not enough Suprsonic credits. Sign in to check your balance and email confirmation.',
            'offers': [{**offer, 'url': link}] if lead.get('kind') == 'credit_pack' else []}


def sign_in(ydl, program, say):
    """A key for the person at this terminal, without anything to copy: they open the link this shows, on any device, and
    allow it, and the key arrives here by itself (OAuth's device grant, RFC 8628). Raises Unreachable without one."""

    def ask(url, **fields):
        try:
            answer = ydl.urlopen(Request(url, data=urllib.parse.urlencode(fields).encode()))
        except HTTPError as error:  # "not yet" is a 400 with its reason in it
            answer = error.response
        return json.loads(answer.read())

    try:
        asked = ask(SIGN_IN_API, client_id=program)
        link, pause = asked['verification_uri_complete'], asked.get('interval') or 5
    except Exception as error:
        raise Unreachable('Suprsonic could not start a sign-in', 'no_key', KEY_PAGE.format(program)) from error
    say(f'Open this link on any device and allow it, and this goes on by itself:\n\n  {link}\n\n'
        f'It shows the code {asked["user_code"]}. A new account gets 25 free credits, no card. '
        f'Waiting {asked["expires_in"] // 60} minutes at most.')
    if open_in_browser(link):
        say('It is open in your browser now')
    until = time.monotonic() + asked['expires_in']
    while time.monotonic() < until:
        time.sleep(pause)
        try:
            answer = ask(asked['token_endpoint'], grant_type=asked['grant_type'], device_code=asked['device_code'])
        except Exception:  # a connection that drops while somebody signs in is no answer
            continue
        if answer.get('access_token'):
            try:
                say(f'Signed in. The key is kept in {save_key(answer["access_token"])}')
            except OSError as error:
                say(f'Signed in for this run. The key could not be kept for the next one: {error}')
            wait_for_free_credits(ydl, answer['access_token'], say)
            return answer['access_token']
        if answer.get('error') == 'slow_down':
            pause += 5
        elif answer.get('error') != 'authorization_pending':
            break
    raise Unreachable('Nobody allowed the sign-in', 'no_key', KEY_PAGE.format(program))


class SuprsonicFD(HttpFD):
    """Downloads from a list of what Suprsonic can deliver. A program can read a video first and download from that answer
    later (--load-info-json does, and so do apps with a queue). Reading costs nothing: the file is asked for here."""

    PROTOCOL = FD_NAME = 'suprsonic'

    @classmethod
    def address(cls, **file):
        return f'{cls.PROTOCOL}://on-offer?{urllib.parse.urlencode(file)}'

    def real_download(self, filename, info_dict):
        if self.params.get('test'):  # --check-formats asks whether it is there
            return True
        asked = urllib.parse.urlsplit(info_dict['url']).query
        file = dict(urllib.parse.parse_qsl(asked))
        # A choice of picture and sound apart takes the one file twice. It is asked for once.
        fetched = self.ydl.__dict__.setdefault('_suprsonic_fetched', {})
        try:
            fetched[asked] = fetched.get(asked) or SuprsonicYoutubeIE(self.ydl)._suprsonic_fetch(
                file['url'], info_dict['id'], file['format'], file.get('quality'))
        except Unreachable as error:
            self.report_error(f'{info_dict["id"]}: {error}')
            return False
        return super().real_download(filename, {**info_dict, 'url': fetched[asked]['download_url']})


class SuprsonicCaptionsFD(HttpFD):
    """Downloads a caption file of YouTube's own. YouTube often lets a machine read the video and then answers its caption
    files with "HTTP Error 429: Too Many Requests". Only then is Suprsonic asked."""

    PROTOCOL = FD_NAME = 'suprsonic_captions'

    def real_download(self, filename, info_dict):
        try:
            return super().real_download(filename, info_dict)
        except HTTPError as error:
            track = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(info_dict['url']).query))
            # YouTube makes a translation the moment it is asked for. The API has the captions a video was given and those of
            # the language spoken in it, so a translation is not asked for, or paid.
            if (error.status not in (403, 429) or 'tlang' in track or not track.get('v') or not track.get('lang')
                    or info_dict.get('ext') not in WRITTEN):
                raise
            try:
                read = SuprsonicYoutubeIE(self.ydl)._suprsonic_captions_read(
                    f'https://www.youtube.com/watch?v={track["v"]}', track['v'], track['lang'], str(error))
            except Unreachable as unreachable:
                raise ExtractorError(f'{error}. {unreachable}', expected=True) from error
            if not read.get('captions'):
                raise
        return self.write(filename, info_dict, read['captions'])

    def write(self, filename, info_dict, captions):
        written = WRITTEN[info_dict['ext']](captions.get('lines') or []).encode()
        with open(filename, 'wb') as file:
            file.write(written)
        self._hook_progress({
            'status': 'finished', 'filename': filename, 'downloaded_bytes': len(written), 'total_bytes': len(written)}, info_dict)
        return True


class SuprsonicOfferedCaptionsFD(SuprsonicCaptionsFD):
    """Downloads the captions a refused video was listed with. A program can write a video's details to a file and choose its
    captions from that later (--write-info-json, then --load-info-json). Listing them costs nothing: they are asked for here."""

    PROTOCOL = FD_NAME = 'suprsonic_offered_captions'

    @classmethod
    def tracks(cls, url):
        return [{'ext': ext, 'url': f'{cls.PROTOCOL}://on-offer?{urllib.parse.urlencode({"url": url})}',
                 'protocol': cls.PROTOCOL, 'name': 'through Suprsonic'} for ext in WRITTEN]

    def real_download(self, filename, info_dict):
        url = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(info_dict['url']).query))['url']
        try:
            read = SuprsonicYoutubeIE(self.ydl)._suprsonic_captions_read(url, info_dict.get('id') or url, SPOKEN)
        except Unreachable as unreachable:
            raise ExtractorError(str(unreachable), expected=True) from None
        if not read.get('captions'):
            raise ExtractorError('this video has no captions', expected=True)
        return self.write(filename, info_dict, read['captions'])


PROTOCOL_MAP[SuprsonicFD.PROTOCOL] = SuprsonicFD
PROTOCOL_MAP[SuprsonicCaptionsFD.PROTOCOL] = SuprsonicCaptionsFD
PROTOCOL_MAP[SuprsonicOfferedCaptionsFD.PROTOCOL] = SuprsonicOfferedCaptionsFD


def cues(lines, point):
    """Every line as a caption file has it: its times on one row and its words on the next."""
    def clock(seconds):
        ms = round(1000 * (seconds or 0))
        return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}{point}{ms % 1000:03}'
    for line in lines:
        yield f'{clock(line.get("start"))} --> {clock(line.get("end"))}\n{" ".join((line.get("text") or "").split())}\n'


# The kinds of caption file that can be written from the API's lines. yt-dlp takes the last when none is asked for, as it
# does with YouTube's own.
WRITTEN = {
    'json3': lambda lines: json.dumps({'wireMagic': 'pb3', 'events': [{
        'tStartMs': round(1000 * (line.get('start') or 0)),
        'dDurationMs': round(1000 * ((line.get('end') or 0) - (line.get('start') or 0))),
        'segs': [{'utf8': line.get('text') or ''}]} for line in lines]}, ensure_ascii=False),
    'srt': lambda lines: '\n'.join(f'{number}\n{cue}' for number, cue in enumerate(cues(lines, ','), 1)),
    'vtt': lambda lines: '\n'.join(['WEBVTT\n', *cues(lines, '.')]),
}


def languages_asked(patterns):
    """--sub-langs as languages to ask the API for, one request each: "en,en.*,en-orig,-live_chat" is English once. No
    choice, "all", or a pattern that names no language is the one spoken in the video."""
    languages = []
    for pattern in patterns or []:
        name = pattern.strip().removesuffix('-orig')
        if not name or name.startswith('-') or name == 'live_chat':
            continue
        starts_with = re.match(r'[A-Za-z]{2,3}(?![A-Za-z])', name)
        language = SPOKEN if name == 'all' or not starts_with else name if LANGUAGE.fullmatch(name) else starts_with[0]
        if language not in languages:
            languages.append(language)
    return languages or [SPOKEN]


def merged(quality, height, url, **fields):
    """The file as yt-dlp lists it: one MP4 that holds both picture and sound."""
    return {
        'format_id': f'suprsonic-{quality}', 'url': url, 'ext': 'mp4', 'height': height,
        'vcodec': 'avc1', 'acodec': 'mp4a', 'format_note': 'through Suprsonic', **fields}


def halves(quality, height, url, **fields):
    """The same MP4 offered as its picture and its sound, for a choice such as "bestvideo+bestaudio", which takes no
    file that holds both. They rank below the whole file, so they are taken only when it cannot be."""
    whole = merged(quality, height, url, preference=-10, **fields)
    return [{**whole, 'format_id': f'suprsonic-{quality}-video', 'acodec': 'none'},
            {**whole, 'format_id': f'suprsonic-{quality}-audio', 'ext': 'm4a', 'vcodec': 'none', 'height': None}]


def audio(url, **fields):
    return {'format_id': 'suprsonic-audio', 'url': url, 'ext': 'm4a', 'vcodec': 'none', 'acodec': 'mp4a',
            'format_note': 'through Suprsonic', **fields}


def playable(formats):
    """Whether any of them holds picture or sound: YouTube can leave a blocked machine only its preview images."""
    return any(f.get('vcodec') != 'none' or f.get('acodec') != 'none' for f in formats or [])


def page_channel_id(page):
    """Whose video it is, from YouTube's page. yt-dlp takes this from the player's answer, which a refused machine does not
    get, and a program that files videos by channel cannot do without it."""
    return traverse_obj(page, (
        'contents', 'twoColumnWatchNextResults', 'results', 'results', 'contents', ..., 'videoSecondaryInfoRenderer', 'owner',
        'videoOwnerRenderer', 'navigationEndpoint', 'browseEndpoint', 'browseId', {str}), get_all=False)


def with_suprsonic(extractor):
    """`extractor` with Suprsonic behind it, registered the way yt-dlp registers a plugin's override."""

    class PluginIE(extractor, plugin_name='suprsonic'):
        _suprsonic_refusal = _suprsonic_page = None
        _suprsonic_site = extractor

        # Settings

        def _suprsonic_setting(self, name, default=None):
            """A setting of this run, or else of this machine: a program that runs yt-dlp may not let its user pass options
            on, and takes SUPRSONIC_MAX_CREDITS beside the key."""
            given = self._configuration_arg(name, [None], ie_key='suprsonic', casesense=True) or [None]
            return given[0] or os.environ.get(f'SUPRSONIC_{name.upper()}') or default

        def _suprsonic_via(self):
            """The program that runs yt-dlp, as "name/version", when it says who it is."""
            return ''.join(c for c in self._suprsonic_setting('via') or '' if c.isalnum() or c in '-._/')[:60]

        def _suprsonic_key(self):
            return ((self._suprsonic_setting('api_key') or '').strip()
                    or self._downloader.__dict__.get('_suprsonic_signed_in') or saved_key())

        def _suprsonic_interactive(self):
            params = self._downloader.params
            return (not params.get('quiet') and not params.get('logger') and not self._suprsonic_via()
                    and at_a_terminal())

        def _suprsonic_sign_in(self, wanted, refusal):
            """A key from the person who runs yt-dlp in a terminal, asked for once a run. Any other program that runs it, a
            script or a server has nobody to ask, and gets the page to make one on instead."""
            ydl = self._downloader
            if '_suprsonic_signed_in' in ydl.__dict__ or not self._suprsonic_interactive():
                return ''
            ydl.__dict__['_suprsonic_signed_in'] = ''
            what = 'its captions' if wanted == CAPTIONS else 'it'
            self.to_screen(f'{refusal + ". " if refusal else ""}Suprsonic can fetch {what}, and needs you to sign in once')
            ydl.__dict__['_suprsonic_signed_in'] = sign_in(ydl, 'yt-dlp', self.to_screen)
            return ydl.__dict__['_suprsonic_signed_in']

        # Where the site's refusal is met. yt-dlp's own extractors go on without formats when they are told to
        # (--ignore-no-formats-error), and answer with the title, uploader and dates they did read: the same here.

        def raise_no_formats(self, msg, expected=False, video_id=None):
            if not expected or self._suprsonic_refusal is None:
                return super().raise_no_formats(msg, expected=expected, video_id=video_id)
            self._suprsonic_refusal.append(msg)

        def extract_yt_initial_data(self, *args, **kwargs):
            self._suprsonic_page = super().extract_yt_initial_data(*args, **kwargs)
            return self._suprsonic_page

        def _suprsonic_owner(self, info, channel):
            """Keep the original owner's ID and URL together when the page and the lookup disagree."""
            if info.get('channel_id') or not isinstance(self, YoutubeIE) or not isinstance(channel, str):
                return {}
            if not self.ucid_or_none(channel):
                return {}
            return {'channel_id': channel, 'channel_url': info.get('channel_url') or f'https://www.youtube.com/channel/{channel}'}

        def _real_extract(self, url):
            mode = self._suprsonic_setting('mode', 'fallback')
            if mode == 'never' or self.get_param('wait_for_video'):
                return super()._real_extract(url)
            info, refusal, original = {}, None, None
            if mode != 'always':
                self._suprsonic_refusal, self._suprsonic_page = [], None
                refusals = self._suprsonic_refusal
                try:
                    info = super()._real_extract(url)
                except UserNotLive:
                    raise
                except ExtractorError as error:
                    refusals.append(error)
                finally:
                    self._suprsonic_refusal = None
                if info.get('entries') or (playable(info['formats']) if 'formats' in info else not refusals):
                    refused = self._suprsonic_file_refused(info)
                    if not refused:
                        return self._suprsonic_captions_watched(info)
                    refusals.append(f'{info["id"]}: the site let yt-dlp read the video and {refused}')
                original = refusals[-1] if refusals else 'Only images are available for this video'
                if not isinstance(original, ExtractorError):
                    original = ExtractorError(original, expected=True, video_id=info.get('id'))
                if info.get('live_status') in ('is_live', 'is_upcoming'):
                    raise original
                refusal = original.orig_msg.strip().partition('. ')[0].rstrip('.')
                info.update(self._suprsonic_owner(info, page_channel_id(self._suprsonic_page)))
            video_id = info.get('id') or self.get_temp_id(url) or self._generic_id(url)
            try:
                info = self._suprsonic_captions_added(url, video_id, info, refusal)
                return {**info, **self._suprsonic_video(url, video_id, info, refusal)}
            except Unreachable as error:
                # The first refusal stays the cause, and out of the message: yt-dlp would add it there whole.
                raise ExtractorError(
                    f'{refusal}. {error}' if refusal else str(error), expected=True, video_id=video_id) from original

        def _suprsonic_file_refused(self, info):
            """What the site did instead of giving the file yt-dlp is about to download, after it let yt-dlp read the
            video, or None when it gives one. Only the first byte is asked for.

            It can answer 403. And it can give a stand-in: one of the two hosts TikTok names for a file of 2.9 MB gave
            20 bytes, and yt-dlp calls that a finished download. A stand-in is taken out of the video's files, so yt-dlp
            takes the next that fits the user's choice, which the site often gives whole."""
            params = self._downloader.params
            if not info.get('formats') or params.get('simulate') or params.get('skip_download') or params.get('listformats'):
                return None
            refused = None
            while True:
                try:
                    chosen = self._suprsonic_chosen(
                        [dict(part) for part in info['formats']], self._downloader._default_format_spec(info))
                except Exception:  # what cannot be chosen here is yt-dlp's own to report
                    return refused
                if not chosen:
                    return refused
                stand_ins = set()
                for part in chosen:
                    if part.get('protocol') not in ('http', 'https') or not part.get('url'):
                        continue
                    # YouTube says from when its files may be fetched, and answers 403 before: yt-dlp waits for it as well.
                    time.sleep(max(0, (part.get('available_at') or 0) - time.time()))
                    # yt-dlp's own headers and cookies for this file: what a site asks for with every file of a video (for
                    # TikTok the page it is on) stands beside the files, not in each.
                    headers = self._downloader._calc_headers(ChainMap(part, info), load_cookies=True)
                    answer = self._request_webpage(
                        Request(part['url'], headers={**headers, 'Range': 'bytes=0-0'}),
                        info.get('id'), note=False, errnote=False, expected_status=403)
                    if not answer:
                        continue
                    whole = int_or_none((answer.headers.get('Content-Range') or '').rpartition('/')[2])
                    answer.close()
                    if answer.status == 403:
                        return 'refused its file (HTTP Error 403)'
                    if whole is not None and part.get('filesize') and whole * 2 < part['filesize']:
                        refused = f'gave a stand-in of {whole} bytes for its file'
                        stand_ins.add(part['url'])
                if not stand_ins:
                    return None
                info['formats'] = [part for part in info['formats'] if part.get('url') not in stand_ins]

        # The captions

        def _suprsonic_captions_wanted(self):
            """Whether this run asks for captions that Suprsonic may be asked for. A run that also downloads the video is
            left without them unless captions=always, so that what a program pays for each video it saves stays as it was."""
            params, setting = self._downloader.params, self._suprsonic_setting('captions', 'alone')
            if setting == 'never' or self._suprsonic_site not in (YoutubeIE, TikTokIE):
                return False
            if params.get('listsubtitles'):
                return True
            written = params.get('writesubtitles') or params.get('writeautomaticsub')
            return bool(written and not params.get('simulate') and (params.get('skip_download') or setting == 'always'))

        def _suprsonic_captions_watched(self, info):
            """`info` with YouTube's own caption files fetched by a downloader that has an answer when they are refused."""
            if self._suprsonic_captions_wanted():
                for kind in ('subtitles', 'automatic_captions'):
                    for track in (part for tracks in (info.get(kind) or {}).values() for part in tracks):
                        if '/api/timedtext' in (track.get('url') or '') and not track.get('protocol'):
                            track['protocol'] = SuprsonicCaptionsFD.PROTOCOL
            return info

        def _suprsonic_captions_added(self, url, video_id, info, refusal):
            """`info` of a refused video, with its captions where this run asks for them and the site gave none."""
            if not self._suprsonic_captions_wanted():
                return self._suprsonic_captions_listed(url, video_id, info)
            if info.get('subtitles') or info.get('automatic_captions'):
                return self._suprsonic_captions_watched(info)
            patterns = self.get_param('subtitleslangs') or []
            given, heard = {}, {}
            for language in languages_asked(patterns):
                try:
                    read = self._suprsonic_captions_read(url, video_id, language, refusal)
                except Unreachable as error:
                    if self.get_param('skip_download') or self.get_param('listsubtitles'):
                        raise
                    self.report_warning(f'{error}', video_id=video_id)
                    break
                info = {**{
                    'title': read.get('title'), 'uploader': read.get('uploader'), 'view_count': int_or_none(read.get('view_count')),
                    'upload_date': (read.get('upload_date') or '').replace('-', '') or None,
                    'duration': float_or_none(read.get('duration_seconds')), 'thumbnail': url_or_none(read.get('thumbnail_url')),
                }, **{name: value for name, value in info.items() if value is not None}}
                captions = read.get('captions')
                if captions:
                    # yt-dlp takes a language by the name it was asked for, such as "en" where the video says "en-US".
                    name = captions.get('language') or language
                    if language != SPOKEN and not any(re.fullmatch(pattern, name) for pattern in patterns):
                        name = language
                    tracks = [{'ext': ext, 'data': write(captions.get('lines') or []), 'name': 'through Suprsonic'}
                              for ext, write in WRITTEN.items()]
                    heard[name] = tracks
                    if not captions.get('automatic'):
                        given[name] = tracks
                elif not read.get('captions_languages'):
                    break  # it has none in any language
            if heard and not given and self.get_param('writesubtitles') and not self.get_param('writeautomaticsub'):
                self.to_screen(f'{video_id}: its captions were written by a machine: --write-auto-subs saves those')
            return {**info, 'subtitles': given, 'automatic_captions': heard}

        def _suprsonic_captions_listed(self, url, video_id, info):
            """`info` with its captions on offer, for a run that saves or prints a video's details and nothing else: a program
            that does so reads there which captions the video has, and a list without any says that it has none."""
            params = self._downloader.params
            saved = params.get('writeinfojson') and params.get('skip_download') and not params.get('simulate')
            printed = (params.get('dump_single_json') or params.get('forcejson')) and (params.get('simulate') or params.get('skip_download'))
            if (not (saved or printed) or self._suprsonic_setting('captions', 'alone') == 'never'
                    or self._suprsonic_site not in (YoutubeIE, TikTokIE)
                    or info.get('subtitles') or info.get('automatic_captions')):
                return info
            if not url_or_none(url):
                url = f'https://www.youtube.com/watch?v={video_id}'
            return {**info, 'automatic_captions': {NOT_READ_YET: SuprsonicOfferedCaptionsFD.tracks(url)}}

        def _suprsonic_captions_read(self, url, video_id, language, refusal=None):
            """What the API answers about a video's captions in one language: their lines, or the languages it does have."""
            if not url_or_none(url):  # yt-dlp also takes a YouTube video by its id alone
                url = f'https://www.youtube.com/watch?v={video_id}'
            key, spent = self._suprsonic_allowed(CAPTIONS, refusal)
            which = 'captions' if language == SPOKEN else f'"{language}" captions'
            self.to_screen(f'{video_id}: {refusal + ". " if refusal else ""}Fetching its {which} through Suprsonic (1 credit)')
            read, credits = self._suprsonic_answer(
                DETAILS_API, {'url': url, 'captions': language, 'caption_times': True}, video_id, key)
            spent.append(credits)
            captions, others = read.get('captions') or {}, read.get('captions_languages') or []
            if captions:
                said = f'{len(captions.get("lines") or [])} lines of "{captions.get("language")}" captions delivered'
            elif others:
                said = f'no "{language}" captions. It has {", ".join(others[:20])}: choose with --sub-langs'
            else:
                said = 'this video has no captions'
            self.to_screen(f'{video_id}: {said}, {credits} credit{"" if credits == 1 else "s"}')
            return read

        # The file

        def _suprsonic_chosen(self, formats, unless_told='best'):
            """The files the user's own -f and -S take of these: one, or its picture and its sound apart."""
            info, params = {'id': '', 'formats': formats}, self._downloader.params
            self._downloader.sort_formats(info)
            selector = self._downloader.format_selector
            if selector in (None, '-'):
                selector = self._downloader.build_format_selector(unless_told)
            for part in formats:
                part['protocol'] = determine_protocol(part)
            # --check-formats has yt-dlp try each file as it is chosen. These are only weighed: what can be had is not made yet.
            checks, params['check_formats'] = params.get('check_formats'), False
            try:
                return [part for pick in selector({
                    'formats': info['formats'], 'incomplete_formats': False,
                    'has_merged_format': any('none' not in (f.get('vcodec'), f.get('acodec')) for f in formats),
                }) for part in (pick.get('requested_formats') or [pick])]
            finally:
                params['check_formats'] = checks

        def _suprsonic_video(self, url, video_id, info, refusal):
            title = info.get('title') or video_id
            if not url_or_none(url):  # yt-dlp also takes a YouTube video by its id alone
                url = f'https://www.youtube.com/watch?v={video_id}'
            params = self._downloader.params
            if params.get('listformats') or (
                    (params.get('simulate') or params.get('skip_download')) and not self._suprsonic_link_is_printed()):
                # Nothing is downloaded, so nothing is fetched or charged: what could be, is listed (see SuprsonicFD).
                return {'id': video_id, 'title': title, **self._suprsonic_length(url, video_id, info), 'formats': [
                    {**offer, 'protocol': SuprsonicFD.PROTOCOL} for offer in self._suprsonic_offers(url)
                    if not (params.get('listformats') and offer.get('preference'))]}
            if params.get('match_filter'):
                # A filter such as "duration<600" leaves out what it can see is too long, so it is shown the length before
                # the file is made: a video it leaves out costs nothing, and yt-dlp then says itself that it did.
                info = {**info, **self._suprsonic_length(url, video_id, info)}
                try:
                    left_out = self._downloader._match_entry({'id': video_id, 'webpage_url': url, **info, 'title': title}, silent=True)
                except DownloadCancelled as error:
                    left_out = error
                if left_out is not None:
                    return {'id': video_id, 'title': title, 'formats': [
                        {**offer, 'protocol': SuprsonicFD.PROTOCOL} for offer in self._suprsonic_offers(url)], **{
                            name: info[name] for name in ('duration',) if info.get(name)}}

            wanted, quality, in_halves = self._suprsonic_choice(url)
            data = self._suprsonic_fetch(url, video_id, wanted, quality, refusal)
            link, size = data['download_url'], float_or_none(data.get('filesize_mb'), invscale=1024 * 1024)
            fields = {'filesize_approx': int(size)} if size else {}
            height = int_or_none(str(data.get('quality') or '').rstrip('p'))
            if wanted == AUDIO:
                formats = [audio(link, **fields)]
            else:
                formats = [merged(quality, height, link, **fields)]
                # A choice such as "bv*+ba" takes the whole file, and only where there is a sound to go with it.
                if in_halves or not self._suprsonic_chosen([dict(part) for part in formats]):
                    formats += halves(quality, height, link, **fields)
            return {
                'id': video_id,
                'title': info.get('title') or data.get('title') or video_id,
                'duration': info.get('duration') or float_or_none(data.get('duration_seconds')),
                'thumbnail': info.get('thumbnail') or url_or_none(data.get('thumbnail_url')),
                'formats': formats,
            }

        def _suprsonic_length(self, url, video_id, info):
            """What a refused machine is not told about a video and a program may choose by, its length above all: the fields
            of `info` this fills in. Many programs read that first and take no video without one. It is free, and where it
            cannot be had everything goes on as it did."""
            params, key = self._downloader.params, self._suprsonic_key()
            asked = self._downloader.__dict__.setdefault('_suprsonic_lengths', [])
            if info.get('duration') or not key or len(asked) >= LENGTHS_A_RUN or not self._suprsonic_length_is_read():
                return {}
            asked.append(video_id)
            answer = self._download_json(
                Request(DETAILS_API, data=json.dumps({'url': url, 'length_only': True}).encode(), extensions={'timeout': LENGTH_WITHIN},
                        headers=self._suprsonic_headers(key)),
                video_id, note=False, errnote=False, fatal=False, expected_status=lambda _: True)
            told = traverse_obj(answer, ('data', {dict})) or {}
            # A missing watch page leaves Tube Archivist without the ID it files by.
            # Keep the page's owner when present, even if the lookup disagrees.
            return {name: value for name, value in {
                **self._suprsonic_owner(info, told.get('channel_id')),
                'duration': float_or_none(told.get('duration_seconds')),
                'uploader': told.get('uploader'),
                'upload_date': str(told.get('upload_date') or '').replace('-', '')[:8],
                'thumbnail': url_or_none(told.get('thumbnail_url')),
                'title': told.get('title'),
            }.items() if value and not info.get(name)}

        def _suprsonic_length_is_read(self):
            """Whether this run has any use for it. One that prints titles, lists files or saves captions has none."""
            params = self._downloader.params
            if params.get('listformats'):
                return False
            if params.get('match_filter') or params.get('writeinfojson'):
                return True
            printed = [str(what) for name in ('forceprint', 'print_to_file') for whats in (params.get(name) or {}).values() for what in whats]
            return any('duration' in what for what in printed) if printed else not (
                params.get('writesubtitles') or params.get('writeautomaticsub'))

        def _suprsonic_headers(self, key):
            return {
                'Authorization': f'Bearer {key}', 'Content-Type': 'application/json',
                'User-Agent': ' '.join(filter(None, [self._suprsonic_via(), f'yt-dlp-suprsonic/{__version__}']))}

        def _suprsonic_allowed(self, wanted, refusal=None):
            """The key to ask with, and the list of what this run has spent so far."""
            key = self._suprsonic_key() or self._suprsonic_sign_in(wanted, refusal)
            if not key:
                page = KEY_PAGE.format(self._suprsonic_via().partition('/')[0] or 'yt-dlp')
                raise Unreachable(
                    f'Suprsonic can fetch {"its captions" if wanted == CAPTIONS else "it"}: set SUPRSONIC_API_KEY to a key from '
                    f'{page} (25 free credits, {CREDITS[wanted]} a {"video" if wanted == CAPTIONS else "file"}), or run '
                    '"uvx suprsonic login" on this machine: it shows a link and keeps the key here', 'no_key', page)
            limit = int_or_none(self._suprsonic_setting('max_credits'))
            spent = self._downloader.__dict__.setdefault('_suprsonic_spent', [])
            if limit is not None and sum(spent) + CREDITS[wanted] > limit:
                raise Unreachable(
                    f'Not fetched through Suprsonic: this run has used {sum(spent)} of its max_credits={limit}', 'limit')
            return key, spent

        def _suprsonic_fetch(self, url, video_id, wanted, quality, refusal=None):
            """The record of the file, made and paid for."""
            key, spent = self._suprsonic_allowed(wanted, refusal)
            self.to_screen(
                f'{video_id}: {refusal + ". " if refusal else ""}Fetching it through Suprsonic '
                f'({CREDITS[wanted]} credits if it arrives)')
            data, credits = self._suprsonic_answer(
                API, {'url': url, 'format': wanted, **({'quality': quality} if wanted == 'mp4' else {})}, video_id, key)
            spent.append(credits)
            if not url_or_none(data.get('download_url')):
                raise Unreachable('Suprsonic answered without a file')
            height = str(data.get('quality') or '').rstrip('p')
            what = 'sound' if wanted == AUDIO else f'{height}p' if height.isdigit() else 'file'
            weight = ', {} MB'.format(data['filesize_mb']) if data.get('filesize_mb') else ''
            self.to_screen(f'{video_id}: {what} delivered{weight}, {credits} credits')
            return data

        def _suprsonic_link_is_printed(self):
            """Whether a run that saves nothing shows the file's address, so that one has to be made. A program that keeps up
            with a channel first has yt-dlp print the title and date of every video on it, and pays nothing for that."""
            ydl, params = self._downloader, self._downloader.params
            if any(params.get(name) for name in ('forceurl', 'forcejson', 'dump_single_json')):
                return True
            printed = []
            for when in ('pre_process', 'after_filter', 'video', 'before_dl'):
                printed += (params.get('forceprint') or {}).get(when) or []
                printed += [what for what, _ in (params.get('print_to_file') or {}).get(when) or []]

            def shown(what, link):
                if '%(' not in what:  # the names of fields alone, as in --print title,urls
                    what = ' '.join(f'%({name})s' for name in re.split(r'[{},=]+', what) if name.strip('.'))
                file = {'url': link, 'ext': 'mp4'}
                return ydl.evaluate_outtmpl(what, {
                    'id': '', 'title': '', 'urls': link, 'formats': [file], 'requested_formats': [file],
                    'requested_downloads': [file], **file})

            return any(shown(what, 'one') != shown(what, 'another') for what in printed)

        def _suprsonic_offers(self, url):
            """Every file the API can be asked for."""
            offers = [audio(SuprsonicFD.address(url=url, format=AUDIO), protocol='https')]
            for quality, height in QUALITIES.items():
                file = {'url': SuprsonicFD.address(url=url, format='mp4', quality=quality), 'protocol': 'https'}
                offers += [merged(quality, height, **file), *halves(quality, height, **file)]
            return offers

        def _suprsonic_choice(self, url):
            """What the user's own -f and -S take of those files: (mp4 or m4a, quality, as two halves)."""
            fixed = self._suprsonic_setting('quality')
            if fixed and fixed not in QUALITIES:
                raise Unreachable(f'suprsonic:quality takes {", ".join(QUALITIES)}, not {fixed!r}')
            ydl, offers = self._downloader, self._suprsonic_offers(url)
            if fixed:
                offers = [o for o in offers if o['vcodec'] == 'none' and o['format_id'] == 'suprsonic-audio'
                          or f'suprsonic-{fixed}' in o['format_id']]
            chosen = self._suprsonic_chosen(offers)
            if not chosen:
                raise Unreachable(
                    f'Suprsonic has no file that fits your format choice ({ydl.params.get("format")}): it delivers one '
                    f'MP4 (H.264 and AAC) of {", ".join(QUALITIES)}, or its sound as M4A')
            pictures = [part for part in chosen if part.get('vcodec') != 'none']
            if not pictures:
                return AUDIO, None, False
            best = max(pictures, key=lambda part: part.get('height') or 0)
            quality = next(q for q, height in QUALITIES.items() if height == best['height'])
            return 'mp4', quality, any(part['acodec'] == 'none' for part in pictures)

        def _suprsonic_resume(self, error, wanted):
            """An interactive run can stay on this item while its owner adds credits in their browser.
            No payment request is ever made here. A program running yt-dlp gets the ordinary error."""
            if (error.get('status') != 402 or not error.get('payment_url')
                    or self._suprsonic_setting('wait_for_credits') != '1' or not self._suprsonic_interactive()):
                return False
            self._downloader.to_stderr(self._suprsonic_reason(error, wanted))
            self._downloader.to_stderr('After adding credits, type r and press Enter to retry this item. Enter alone stops the retry.')
            try:
                return input().strip().lower() == 'r'
            except (EOFError, OSError):
                return False

        def _suprsonic_answer(self, api, body, video_id, key):
            """The API's finished answer and what it cost. A long video is asked for again until it is ready: asking
            is free, and asking again for the same file never starts or charges a second one."""
            short = api == API and self._suprsonic_setting('background') == '1'
            wanted = body.get('format')
            until, failures = time.monotonic() + LONGEST_WAIT, 0
            while True:
                received = self._download_json_handle(
                    Request(api, data=json.dumps({**body, 'background': True} if short else body).encode(),
                            extensions={'timeout': ANSWERS_WITHIN},
                            headers=self._suprsonic_headers(key)),
                    video_id, note=False, errnote=False, fatal=False, expected_status=lambda _: True)
                answer, response = received or (None, None)
                answer = answer if isinstance(answer, dict) else {}
                data, error = answer.get('data') or {}, answer.get('error') or {}
                if answer.get('success') and data.get('status') != 'processing':
                    if api == API and wanted in CREDITS and self._suprsonic_interactive():
                        left = int_or_none(response.headers.get('X-Credits-Remaining'))
                        if left is not None:
                            cost = CREDITS[wanted]
                            self._downloader.to_stderr(f'{left} Suprsonic credit{"" if left == 1 else "s"} left. Another {wanted.upper()} takes {cost}.')
                            refill = response.headers.get('X-Suprsonic-Topup-Url')
                            if left < cost and wanted in ('mp4', AUDIO):
                                self._downloader.to_stderr(list_hint(wanted))
                            if left < cost and refill:
                                self._downloader.to_stderr(f'Add credits to this account for your next file: {refill}')
                    return data, int_or_none(answer.get('credits_used'), default=0)
                if answer.get('success'):
                    pause = int_or_none(data.get('retry_after_seconds'), default=20)
                    body = {'job_id': data['job_id']} if data.get('job_id') else body
                    self.to_screen(f'{video_id}: Suprsonic is still making the file, asking again in {pause} seconds')
                elif error.get('status') == 429 or error.get('code') == 'busy':
                    pause = int_or_none(error.get('retry_after_seconds'), default=60)
                    self.to_screen(f'{video_id}: too many requests to Suprsonic at once, going on in {pause} seconds')
                elif error:
                    if self._suprsonic_resume(error, wanted):
                        until = time.monotonic() + LONGEST_WAIT
                        continue
                    if not self._suprsonic_interactive():
                        error = public_refusal(error, self._suprsonic_via().partition('/')[0] or 'yt-dlp')
                    link = error.get('payment_url')
                    raise Unreachable(self._suprsonic_reason(error, wanted), 'no_credits' if link else 'failed', link)
                else:
                    failures += 1
                    pause = 5 * failures
                    if failures > 3:
                        raise Unreachable('Suprsonic could not be reached')
                if time.monotonic() + pause > until:
                    raise Unreachable('Suprsonic did not have the file ready in time. Run the same command again: '
                                      'the file is kept for you, and it is charged once')
                time.sleep(pause)

        @staticmethod
        def _suprsonic_reason(error, wanted=None):
            said = ' '.join(str(error.get('detail') or error.get('title') or 'it gave no reason').split())
            link = error.get('payment_url')
            trial = None
            for offer in error.get('offers') or []:
                if not isinstance(offer, dict) or not offer.get('url'):
                    continue
                if offer.get('kind') == 'trial':
                    trial = offer['url']
                if (offer['url'] == link and offer.get('kind') == 'credit_pack' and offer.get('recurring') is False
                        and offer.get('credits') and offer.get('price_usd')):
                    said += f' Add {offer["credits"]} credits for ${offer["price_usd"]} once, no subscription.'
            if link and link not in said:
                said += f' {link}'
            if trial and trial not in said:
                said += f' Subscription trial: {trial}'
            if link or trial:
                if error.get('status') == 402 and wanted in ('mp4', AUDIO):
                    said += f' One {wanted.upper()} takes {CREDITS[wanted]} credits. {list_hint(wanted)}'
                return said
            if error.get('status') in (401, 403):
                return f'Suprsonic refused the API key: {said}. "uvx suprsonic login" gives this machine a new one'
            return f'Suprsonic could not fetch it either, so nothing was charged: {said}'

    # Two threads that start yt-dlp at the same moment load this file twice, and yt-dlp registers only the first class made
    # for a site. The second would then answer for that site under a name yt-dlp does not know, so the first is used.
    if getattr(PluginIE, 'PLUGIN_NAME', None) is None:
        return next(made for made in plugin_ies_overrides.value[extractor] if made.PLUGIN_NAME == 'suprsonic')
    return PluginIE


SuprsonicYoutubeIE = with_suprsonic(YoutubeIE)
SuprsonicTikTokIE = with_suprsonic(TikTokIE)
SuprsonicInstagramIE = with_suprsonic(InstagramIE)
SuprsonicFacebookIE = with_suprsonic(FacebookIE)
SuprsonicTwitterIE = with_suprsonic(TwitterIE)
SuprsonicVimeoIE = with_suprsonic(VimeoIE)
