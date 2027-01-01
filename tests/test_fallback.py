"""The plugin against a stand-in for the API and an extractor a site refuses: no network, no key, no credits."""

import json
import logging
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl

import pytest
import yt_dlp
from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import DownloadError

from yt_dlp_plugins.extractor import suprsonic

BLOCKED = 'Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication'
FILE = b'0' * 2048


class Api(BaseHTTPRequestHandler):
    answers, asked, holds = [], [], 0
    # A video's length is free, so it is answered apart: `asked` holds what a run pays for.
    length, lengths = {}, []
    accounts = []

    def do_POST(self):
        sent = self.rfile.read(int(self.headers['Content-Length'])).decode()
        body = json.loads(sent) if sent.startswith('{') else dict(parse_qsl(sent))
        if body.get('length_only'):
            self.lengths.append(body['url'])
            self.send_response(200 if self.length else 502)
            self.end_headers()
            self.wfile.write(json.dumps({'success': bool(self.length), 'data': self.length}).encode())
            return
        self.asked.append({**body, 'path': self.path, 'key': self.headers['Authorization'], 'agent': self.headers['User-Agent']})
        threading.Event().wait(self.holds)
        status, answer, *headers = self.answers.pop(0)
        self.send_response(status)
        for name, value in (headers[0] if headers else {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(json.dumps(answer).encode() if isinstance(answer, dict) else answer)

    def do_GET(self):
        if self.path == '/v1/account':
            account = self.accounts.pop(0) if self.accounts else {'credits': 25}
            self.send_response(200 if account else 502)
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'data': account}).encode())
            return
        if self.path.startswith('/stand-in'):
            self.send_response(206)
            self.send_header('Content-Range', 'bytes 0-0/20')
            self.send_header('Content-Length', '1')
            self.end_headers()
            self.wfile.write(b'B')
            return
        if self.path.startswith('/api/timedtext'):
            self.send_response(429 if 'busy' in self.path else 200)
            self.end_headers()
            self.wfile.write(b'' if 'busy' in self.path else b'WEBVTT from the site')
            return
        wants_the_page = self.path == '/from-the-page' and self.headers['Referer'] != 'https://site.test/abc'
        self.send_response(403 if self.path == '/403' or wants_the_page else 200)
        self.send_header('Content-Length', str(len(FILE)))
        self.end_headers()
        self.wfile.write(FILE)

    def log_message(self, *_):
        pass


@pytest.fixture
def api(monkeypatch, tmp_path_factory):
    server = HTTPServer(('127.0.0.1', 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    monkeypatch.setattr(suprsonic, 'API', f'{base}/v1/video/download')
    monkeypatch.setattr(suprsonic, 'DETAILS_API', f'{base}/v1/video/info')
    monkeypatch.setattr(suprsonic, 'SIGN_IN_API', f'{base}/v1/oauth/device')
    monkeypatch.setattr(suprsonic, 'ACCOUNT_API', f'{base}/v1/account')
    monkeypatch.setattr(suprsonic.webbrowser, 'open', lambda link: False)
    monkeypatch.setattr(suprsonic.time, 'sleep', lambda _: None)
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path_factory.mktemp('config')))
    monkeypatch.setenv('SUPRSONIC_API_KEY', 'omk_test')
    Api.answers, Api.asked, Api.holds, Api.length, Api.lengths, Api.accounts = [], [], 0, {}, [], []
    Api.base = base
    yield Api
    server.shutdown()


def done(api, quality='720', credits=3, **data):
    return 200, {'success': True, 'credits_used': credits, 'data': {
        'status': 'done', 'download_url': f'{api.base}/file', 'quality': quality, 'filesize_mb': 1.5,
        'title': 'Title of the API', 'duration_seconds': 19, **data}}


def refused(status, detail, **more):
    return status, {'success': False, 'error': {'status': status, 'title': 'No', 'detail': detail, **more}}


def run(native, tmp_path=None, download=False, args=None, site=None, **params):
    """`native` stands for what the site let yt-dlp have; a string is its refusal, met after the metadata was read."""

    class SiteIE(InfoExtractor):
        _VALID_URL = r'https?://site\.test/(?P<id>\w+)'

        def _real_extract(self, url):
            if isinstance(native, Exception):
                raise native
            if isinstance(native, str):
                self.raise_no_formats(native, expected=True)
                return {'id': 'abc', 'title': 'Title of the site', 'uploader': 'Someone', 'formats': []}
            return {'id': 'abc', 'title': 'Title of the site', **native}

    ydl = yt_dlp.YoutubeDL({
        'quiet': True, 'no_warnings': True, 'extractor_args': {'suprsonic': args or {}},
        **({'outtmpl': str(tmp_path / '%(id)s.%(ext)s')} if tmp_path else {}), **params}, auto_init=False)
    plugin = suprsonic.with_suprsonic(SiteIE)
    plugin._suprsonic_site = site or SiteIE
    ydl.add_info_extractor(plugin())
    return ydl.extract_info('https://site.test/abc', download=download)


OWN = {'formats': [{'format_id': '18', 'url': 'https://site.test/v.mp4', 'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'mp4a'}]}
IMAGES = {'formats': [{'format_id': 'sb0', 'url': 'https://site.test/sb', 'ext': 'mhtml', 'vcodec': 'none', 'acodec': 'none'}]}


def test_a_video_the_site_gives_is_left_to_yt_dlp(api):
    assert run(OWN)['format_id'] == '18'
    assert api.asked == []


def test_a_refused_video_is_fetched_and_keeps_what_the_site_told(api):
    api.answers = [done(api)]
    info = run(BLOCKED)
    assert (info['title'], info['uploader'], info['height'], info['duration']) == ('Title of the site', 'Someone', 720, 19)
    assert info['url'] == f'{api.base}/file'
    assert api.asked[0]['url'] == 'https://site.test/abc' and api.asked[0]['format'] == 'mp4'
    assert api.asked[0]['key'] == 'Bearer omk_test' and api.asked[0]['agent'].startswith('yt-dlp-suprsonic/')


def test_a_file_that_takes_a_while_to_make_is_waited_for(api):
    """The API keeps the request open while it works, for longer than yt-dlp waits for a silent host."""
    api.answers, api.holds = [done(api), done(api, credits=0)], 2
    assert run(BLOCKED, socket_timeout=1)['height'] == 720
    assert len(api.asked) == 1


def test_an_extractor_that_stops_and_one_that_has_only_images_are_refusals_too(api):
    from yt_dlp.utils import ExtractorError
    api.answers = [done(api), done(api)]
    assert run(ExtractorError('Your IP address is blocked', expected=True))['title'] == 'Title of the API'
    assert run(IMAGES)['height'] == 720


@pytest.mark.parametrize(('choice', 'asked'), [
    ({}, ('mp4', 'best')),
    ({'format': 'best[height<=720]'}, ('mp4', '720')),
    ({'format': 'bv*[height<=480]+ba/b[height<=480]'}, ('mp4', '480')),
    ({'format_sort': ['res:1080']}, ('mp4', '1080')),
    ({'format': 'bestaudio/best'}, ('m4a', None)),
    ({'format': 'best[height<=720]', 'args': {'quality': ['1080']}}, None),
    ({'args': {'quality': ['360']}}, ('mp4', '360')),
])
def test_the_file_asked_for_is_the_one_the_users_own_choice_takes(api, choice, asked):
    api.answers = [done(api, str(asked[1]) if asked and asked[1] not in (None, 'best') else '720')]
    if asked is None:
        with pytest.raises(DownloadError, match='no file that fits'):
            run(BLOCKED, **choice)
        assert api.asked == []
        return
    run(BLOCKED, **choice)
    assert (api.asked[0]['format'], api.asked[0].get('quality')) == asked


@pytest.mark.parametrize('choice', [
    'bv*+ba', 'bestvideo*+bestaudio', 'bv*[height<=1080]+ba', 'bv*[ext=mp4]+ba[ext=m4a]'])
def test_a_choice_that_wants_a_sound_beside_the_picture_takes_the_whole_file(api, tmp_path, choice):
    """These name no file that holds both, so without a sound in the list yt-dlp finds nothing, after the file was paid."""
    api.answers = [done(api)]
    assert run(BLOCKED, tmp_path, download=True, format=choice)['format_id'].count('+') == 0
    assert [file.name for file in tmp_path.iterdir()] == ['abc.mp4']


@pytest.mark.parametrize('checks', [True, 'selected'])
def test_checking_formats_does_not_check_what_is_not_made_yet(api, checks):
    api.answers = [done(api)]
    assert run(BLOCKED, format='bv*+ba/b', check_formats=checks)['url'] == f'{api.base}/file'
    assert len(api.asked) == 1


@pytest.mark.parametrize('choice', ['best', 'bestvideo[height<=720],bestaudio[format_id$=720-audio]'])
def test_downloading_from_what_was_read_before(api, tmp_path, choice):
    """A program can ask for the details first, for nothing, and download from that answer later, in another process."""
    for checks in (None, True, 'selected'):
        info = run(BLOCKED, skip_download=True, check_formats=checks, format=choice)
        assert info['format_id'].startswith('suprsonic-')
    assert api.asked == []
    kept = json.loads(json.dumps(yt_dlp.YoutubeDL.sanitize_info(info)))
    api.answers = [done(api)]
    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'outtmpl': str(tmp_path / '%(format_id)s.%(ext)s'),
                           'format': choice}) as ydl:
        ydl.process_ie_result(kept, download=True)
    assert len(api.asked) == 1 and api.asked[0]['url'] == info['webpage_url']
    assert [file.read_bytes() for file in tmp_path.iterdir()] == [FILE] * (1 + choice.count(','))


def test_downloading_from_what_was_read_before_says_why_it_cannot(api, tmp_path):
    info = run(BLOCKED, skip_download=True)
    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'outtmpl': str(tmp_path / '%(id)s.%(ext)s'),
                           'extractor_args': {'suprsonic': {'max_credits': ['2']}}}) as ydl:
        with pytest.raises(DownloadError, match='max_credits=2'):
            ydl.process_ie_result(json.loads(json.dumps(ydl.sanitize_info(info))), download=True)
    assert api.asked == [] and list(tmp_path.iterdir()) == []


def refuse_like_youtube(monkeypatch):
    player = {'playabilityStatus': {'status': 'LOGIN_REQUIRED', 'reason': BLOCKED}}
    page = {'contents': {'twoColumnWatchNextResults': {'results': {'results': {'contents': [
        {'videoSecondaryInfoRenderer': {'owner': {'videoOwnerRenderer': {
            'title': {'runs': [{'text': 'jawed'}]},
            'navigationEndpoint': {'browseEndpoint': {'browseId': 'UC4QobU6STFB0P71PMvOGN5A'}}}}}}]}}}},
        'playerOverlays': {'playerOverlayRenderer': {'videoDetails': {'playerOverlayVideoDetailsRenderer': {
            'title': {'simpleText': 'Me at the zoo'}}}}}}
    monkeypatch.setattr(suprsonic.SuprsonicYoutubeIE.__mro__[1], '_download_initial_webpage', lambda *_, **__: '<html>')
    monkeypatch.setattr(suprsonic.SuprsonicYoutubeIE.__mro__[1], '_extract_player_responses', lambda *_, **__: ([player], {}))
    monkeypatch.setattr(yt_dlp.extractor.youtube._base.YoutubeBaseInfoExtractor, 'extract_yt_initial_data', lambda *_, **__: page)


def test_a_refused_machine_still_tells_whose_video_it_is(monkeypatch):
    refuse_like_youtube(monkeypatch)
    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
        info = ydl.extract_info('https://www.youtube.com/watch?v=jNQXAC9IVRw', download=False)
    assert (info['title'], info['channel'], info['channel_id']) == ('Me at the zoo', 'jawed', 'UC4QobU6STFB0P71PMvOGN5A')
    assert info['channel_url'] == 'https://www.youtube.com/channel/UC4QobU6STFB0P71PMvOGN5A'


@pytest.mark.parametrize('page, supplied, expected', [
    (False, 'UC4QobU6STFB0P71PMvOGN5A', 'UC4QobU6STFB0P71PMvOGN5A'),
    (True, 'UCBR8-60-B28hp2BmDPdntcQ', 'UC4QobU6STFB0P71PMvOGN5A'),
    (False, None, None),
    (False, 'jawed', None),
])
def test_archive_reads_the_channel_with_the_free_length(api, monkeypatch, page, supplied, expected):
    refuse_like_youtube(monkeypatch)
    if not page:
        monkeypatch.setattr(yt_dlp.extractor.youtube._base.YoutubeBaseInfoExtractor, 'extract_yt_initial_data',
                            lambda *_, **__: {})
    api.length = {'duration_seconds': 19, 'title': 'Me at the zoo', 'uploader': 'jawed', 'channel_id': supplied}
    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
        info = ydl.extract_info('https://www.youtube.com/watch?v=jNQXAC9IVRw', download=False)
    assert info.get('channel_id') == expected
    assert info.get('channel_url') == (f'https://www.youtube.com/channel/{expected}' if expected else None)
    assert info['duration'] == 19 and len(api.lengths) == 1 and not api.asked


def test_a_video_asked_for_by_its_id_alone(api, monkeypatch, tmp_path):
    refuse_like_youtube(monkeypatch)
    api.answers = [done(api)]
    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'outtmpl': str(tmp_path / '%(id)s.%(ext)s')}) as ydl:
        ydl.download(['jNQXAC9IVRw'])
    assert api.asked[0]['url'] == 'https://www.youtube.com/watch?v=jNQXAC9IVRw'
    assert [file.name for file in tmp_path.iterdir()] == ['jNQXAC9IVRw.mp4']


def test_a_strict_choice_of_two_halves_still_finds_its_formats(api):
    api.answers = [done(api)]
    info = run(BLOCKED, format='bestvideo[height<=720]+bestaudio')
    assert [f['format_id'] for f in info['requested_formats']] == ['suprsonic-720-video', 'suprsonic-720-audio']


def test_a_long_video_is_waited_for_and_paid_once(api):
    waiting = 200, {'success': True, 'credits_used': 0, 'data': {
        'status': 'processing', 'job_id': 'vdl_1', 'retry_after_seconds': 30}}
    api.answers = [waiting, refused(429, 'Too many', retry_after_seconds=60), (502, b'<html>'), done(api)]
    assert run(BLOCKED)['height'] == 720
    assert [a.get('job_id') for a in api.asked] == [None, 'vdl_1', 'vdl_1', 'vdl_1']
    assert all('background' not in a for a in api.asked)


def test_audio_continues_on_the_same_job_after_the_owner_refills(api, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(suprsonic, 'at_a_terminal', lambda: True)
    monkeypatch.setattr('builtins.input', lambda: 'r')
    url = 'https://suprsonic.ai/pay'
    api.answers = [
        (200, {'success': True, 'credits_used': 0, 'data': {'status': 'processing', 'job_id': 'vdl_1'}}),
        refused(402, 'One left.', payment_url=url, offers=[
            {'kind': 'credit_pack', 'credits': 500, 'price_usd': 9, 'recurring': False, 'url': url}]),
        (*done(api, credits=2), {'X-Credits-Remaining': '499'}),
    ]
    run(BLOCKED, tmp_path, download=True, quiet=False, format='bestaudio',
        args={'wait_for_credits': ['1'], 'background': ['1'], 'max_credits': ['2']})
    assert (tmp_path / 'abc.m4a').read_bytes() == FILE
    assert [a.get('job_id') for a in api.asked] == [None, 'vdl_1', 'vdl_1']
    assert all(a['background'] for a in api.asked)
    assert all('url' not in a for a in api.asked[1:])
    said = capsys.readouterr().err
    assert '500 credits for $9 once, no subscription' in said and url in said
    assert '499 Suprsonic credits left' in said
    assert 'One M4A takes 2 credits' in said and 'saved.txt --audio' in said


@pytest.mark.parametrize(('left', 'shown'), [(1, True), (2, False)])
def test_terminal_only_offers_more_when_the_next_audio_file_wont_fit(api, left, shown, monkeypatch, capsys):
    monkeypatch.setattr(suprsonic, 'at_a_terminal', lambda: True)
    api.answers = [(*done(api, credits=2), {'x-credits-remaining': str(left), 'x-suprsonic-topup-url': 'https://suprsonic.ai/refill'})]
    run(BLOCKED, quiet=False, format='bestaudio')
    out, err = capsys.readouterr()
    assert ('suprsonic.ai/refill' in err) is shown
    assert 'suprsonic.ai/refill' not in out
    assert 'Another M4A takes 2' in err
    assert ('uvx yt-dlp-suprsonic' in err) is shown


@pytest.mark.parametrize('args,quiet,terminal', [({}, False, True), ({'wait_for_credits': ['1']}, True, True),
    ({'wait_for_credits': ['1']}, False, False), ({'wait_for_credits': ['1'], 'via': ['app']}, False, True)])
def test_automated_runs_and_the_default_never_pause(api, monkeypatch, args, quiet, terminal):
    monkeypatch.setattr(suprsonic, 'at_a_terminal', lambda: terminal)
    monkeypatch.setattr('builtins.input', lambda: pytest.fail('unexpected prompt'))
    api.answers = [refused(402, 'One left.', payment_url='https://suprsonic.ai/pay')]
    with pytest.raises(DownloadError, match='One left' if not args else 'Not enough Suprsonic credits'):
        run(BLOCKED, quiet=quiet, args=args)
    assert len(api.asked) == 1


def test_declining_a_refill_does_not_repeat_the_request(api, monkeypatch):
    monkeypatch.setattr(suprsonic, 'at_a_terminal', lambda: True)
    monkeypatch.setattr('builtins.input', lambda: '')
    api.answers = [refused(402, 'One left.', payment_url='https://suprsonic.ai/pay')]
    with pytest.raises(DownloadError, match='One left'):
        run(BLOCKED, quiet=False, args={'wait_for_credits': ['1']})
    assert len(api.asked) == 1


def test_the_file_lands_on_disk(api, tmp_path):
    api.answers = [done(api)]
    run(BLOCKED, tmp_path, download=True)
    assert (tmp_path / 'abc.mp4').read_bytes() == FILE


@pytest.mark.parametrize(('answer', 'said'), [
    (refused(402, 'You are out of credits.', payment_url='https://suprsonic.ai/pay'), 'https://suprsonic.ai/plans'),
    (refused(401, 'API key not found'), 'refused the API key'),
    (refused(502, 'This video is private.'), 'nothing was charged: This video is private'),
])
def test_a_refusal_of_the_api_names_the_site_first_and_then_what_to_do(api, answer, said):
    api.answers = [answer]
    with pytest.raises(DownloadError) as error:
        run(BLOCKED)
    assert str(error.value).index('not a bot') < str(error.value).index(said)


def test_without_a_key_the_error_says_where_to_get_one(api, monkeypatch):
    monkeypatch.delenv('SUPRSONIC_API_KEY')
    with pytest.raises(DownloadError, match='not a bot.*SUPRSONIC_API_KEY.*25 free credits'):
        run(BLOCKED)
    assert api.asked == []


def sign_in_started(api):
    return 200, {'device_code': 'secret', 'user_code': 'BCDF-GHJK', 'expires_in': 900, 'interval': 5, 'grant_type': 'device',
                 'verification_uri_complete': 'https://suprsonic.ai/app/connect?code=BCDF-GHJK', 'token_endpoint': f'{api.base}/token'}


@pytest.fixture
def terminal(api, monkeypatch):
    """A person at a terminal without a key."""
    monkeypatch.delenv('SUPRSONIC_API_KEY')
    monkeypatch.setattr(suprsonic, 'at_a_terminal', lambda: True)
    return api


def test_in_a_terminal_without_a_key_a_link_is_shown_and_the_download_goes_on(terminal, tmp_path, capsys):
    terminal.answers = [
        sign_in_started(terminal), (400, {'error': 'authorization_pending'}), (400, {'error': 'slow_down'}),
        (200, {'access_token': 'omk_new'}), done(terminal), done(terminal)]
    run(BLOCKED, tmp_path, download=True, quiet=False)
    said = capsys.readouterr().out
    assert 'https://suprsonic.ai/app/connect?code=BCDF-GHJK' in said and 'code BCDF-GHJK' in said
    assert [asked['path'] for asked in terminal.asked] == ['/v1/oauth/device', '/token', '/token', '/token', '/v1/video/download']
    assert terminal.asked[0]['client_id'] == 'yt-dlp' and terminal.asked[1]['device_code'] == 'secret'
    assert terminal.asked[-1]['key'] == 'Bearer omk_new'
    assert saved(tmp_path) == ['abc.mp4']
    # It is kept for the next run, for its owner alone, and nobody is asked again.
    assert os.stat(suprsonic.key_file()).st_mode & 0o777 == 0o600
    run(BLOCKED, tmp_path / 'next', download=True)
    assert terminal.asked[-1]['key'] == 'Bearer omk_new' and not terminal.answers


@pytest.mark.parametrize('answer', [(400, {'error': 'access_denied'}), (400, {'error': 'expired_token'})])
def test_a_sign_in_nobody_allows_leaves_the_refusal_standing(terminal, answer):
    terminal.answers = [sign_in_started(terminal), answer]
    with pytest.raises(DownloadError, match='not a bot.*Nobody allowed the sign-in'):
        run(BLOCKED, quiet=False)
    assert suprsonic.saved_key() == ''


UNCONFIRMED = {'credits': 0, 'welcome_credits': {'status': 'confirm_email', 'credits': 25, 'email': 'owner@example.test',
                                                 'action_url': 'https://suprsonic.ai/app/api'}}


@pytest.mark.parametrize(('accounts', 'said', 'unsaid'), [
    ([{'credits': 40}], [], ['free credits arrive', 'are there']),
    ([UNCONFIRMED, UNCONFIRMED, None, {'credits': 25}], ['"Confirm your email", from support@suprsonic.ai', 'spam', '25 credits are there'], ['owner@']),
    ([UNCONFIRMED, {'credits': 0}], ['Confirm your email'], ['are there']),
    ([UNCONFIRMED, {'credits': 0, 'welcome_credits': {'status': 'held', 'credits': 25}}], ['arrive tomorrow (UTC)'], ['are there']),
    ([None], [], ['free credits arrive', 'are there']),
])
def test_a_new_account_is_told_which_email_its_first_download_waits_for(terminal, tmp_path, capsys, accounts, said, unsaid):
    """31 Dec 2026: a person signed up for this download, allowed it, and it was refused for credits their own inbox held."""
    terminal.answers, terminal.accounts = [sign_in_started(terminal), (200, {'access_token': 'omk_new'}), done(terminal)], [*accounts]
    run(BLOCKED, tmp_path, download=True, quiet=False)
    out = capsys.readouterr().out
    assert all(words in out for words in said) and not any(words in out for words in unsaid)
    assert out.count('Confirm your email') <= 1 and not terminal.accounts and saved(tmp_path) == ['abc.mp4']


def test_a_wait_for_the_email_ends_and_the_download_says_what_is_missing(terminal, monkeypatch):
    monkeypatch.setattr(suprsonic, 'CONFIRMED_WITHIN', 0.2)
    terminal.answers = [sign_in_started(terminal), (200, {'access_token': 'omk_new'}), refused(402, 'Confirm it.')]
    terminal.accounts = [UNCONFIRMED] * 10_000
    with pytest.raises(DownloadError, match='not a bot.*Suprsonic credits|not a bot.*Confirm it'):
        run(BLOCKED, quiet=False)


@pytest.mark.parametrize(('platform', 'environment', 'opens'), [
    ('darwin', {}, True), ('win32', {}, True), ('linux', {'DISPLAY': ':0'}, True), ('linux', {'WAYLAND_DISPLAY': 'w'}, True),
    ('linux', {}, False), ('darwin', {'SSH_CONNECTION': '1'}, False), ('linux', {'DISPLAY': ':0', 'SSH_TTY': '/dev/pts/1'}, False)])
def test_the_link_opens_only_in_a_browser_of_this_machine(monkeypatch, platform, environment, opens):
    for name in ('SSH_CONNECTION', 'SSH_TTY', 'DISPLAY', 'WAYLAND_DISPLAY'):
        monkeypatch.delenv(name, raising=False)
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    opened = []
    monkeypatch.setattr(suprsonic.sys, 'platform', platform)
    monkeypatch.setattr(suprsonic.webbrowser, 'open', lambda link: opened.append(link) or True)
    assert suprsonic.open_in_browser('https://suprsonic.ai/x') is opens and bool(opened) is opens
    monkeypatch.setattr(suprsonic.webbrowser, 'open', lambda link: 1 / 0)
    assert not suprsonic.open_in_browser('https://suprsonic.ai/x')


def test_one_sign_in_is_offered_a_run(terminal):
    terminal.answers = [sign_in_started(terminal), (400, {'error': 'access_denied'})]
    ydl = yt_dlp.YoutubeDL({'no_warnings': True}, auto_init=False)
    plugin = suprsonic.SuprsonicYoutubeIE(ydl)
    with pytest.raises(suprsonic.Unreachable, match='Nobody allowed'):
        plugin._suprsonic_allowed('mp4')
    with pytest.raises(suprsonic.Unreachable, match='set SUPRSONIC_API_KEY'):
        plugin._suprsonic_allowed('mp4')
    assert len(terminal.asked) == 2


@pytest.mark.parametrize('program', [
    {'quiet': True}, {'quiet': False, 'args': {'via': ['some-app/1.0']}}, {'quiet': False, 'logger': logging.getLogger('app')}])
def test_a_program_that_runs_yt_dlp_is_never_held_up_by_a_sign_in(terminal, program):
    with pytest.raises(DownloadError, match='set SUPRSONIC_API_KEY.*uvx suprsonic login'):
        run(BLOCKED, **program)
    assert terminal.asked == []


def test_a_run_stops_at_its_max_credits(api):
    api.answers = [done(api)]
    with pytest.raises(DownloadError, match='max_credits=2'):
        run(BLOCKED, args={'max_credits': ['2']})
    assert api.asked == []


def test_a_look_at_the_formats_or_a_dry_run_costs_nothing(api):
    for params in ({'listformats': True}, {'simulate': True}, {'skip_download': True}):
        run(BLOCKED, **params)
    assert api.asked == []
    api.answers = [done(api)]
    run(BLOCKED, simulate=True, forceurl=True)
    assert len(api.asked) == 1


def test_a_program_that_checks_the_length_first_is_told_it_for_nothing(api, tmp_path, monkeypatch):
    """SupoClip takes no video whose length it cannot read, and YouTube tells a refused machine none."""
    api.length = {'duration_seconds': 635, 'upload_date': '2014-11-10', 'uploader': 'Not the one the site told', 'title': 'Nor this'}
    info = run(BLOCKED, skip_download=True)
    assert (info['duration'], info['upload_date'], info['uploader'], info['title']) == (635, '20141110', 'Someone', 'Title of the site')
    assert run({'formats': [{'url': f'{api.base}/file'}]}, skip_download=True).get('duration') is None and len(api.lengths) == 1
    for unread in ({'listformats': True}, {'simulate': True, 'forceprint': {'video': ['title']}}, {**ONLY_CAPTIONS, 'writesubtitles': True}):
        api.answers = [words()]  # only the last of them asks for anything
        run(BLOCKED, tmp_path, **unread)
    monkeypatch.delenv('SUPRSONIC_API_KEY')
    assert not run(BLOCKED, skip_download=True).get('duration') and len(api.lengths) == 1
    monkeypatch.setenv('SUPRSONIC_API_KEY', 'omk_test')
    run(BLOCKED, simulate=True, forceprint={'video': ['%(title)s %(duration)s']})
    api.length = {}  # what cannot be had holds nothing up
    assert run(BLOCKED, skip_download=True)['format_id'].startswith('suprsonic-') and len(api.lengths) == 3
    assert [asked.get('captions') for asked in api.asked] == ['original'], 'nothing here is paid for but those captions'


def test_a_video_the_users_own_filter_leaves_out_is_not_paid_for(api, tmp_path):
    api.length, api.answers = {'duration_seconds': 635}, [done(api)]
    for filters, saved in ('duration<600', 0), ('duration>600', 1):
        run(BLOCKED, tmp_path, download=True, match_filter=yt_dlp.utils.match_filter_func(filters))
        assert (len(api.asked), len(list(tmp_path.iterdir()))) == (saved, saved)
    with pytest.raises(yt_dlp.utils.DownloadCancelled):
        run(BLOCKED, tmp_path, download=True, match_filter=yt_dlp.utils.match_filter_func(None, 'duration<600'))
    assert len(api.asked) == 1


def test_printing_what_a_video_is_costs_nothing_and_printing_its_link_does(api, tmp_path):
    lists, addresses = tmp_path / 'list.json', tmp_path / 'links.txt'
    for what in ('%(title)s', 'title', 'id,title', '{id,title}', '%(.{id,title,original_url,duration,filename})j'):
        for nothing_saved in ('simulate', 'skip_download'):
            run(BLOCKED, download=True, **{nothing_saved: True}, forceprint={'video': [what]})
            run(BLOCKED, download=True, **{nothing_saved: True}, print_to_file={'video': [(what, str(lists))]})
    # What is printed of a whole list, and what only follows a download, asks for no video's file.
    run(BLOCKED, download=True, simulate=True, print_to_file={'playlist': [('%()j', str(lists))]})
    run(BLOCKED, download=True, skip_download=True, print_to_file={'after_move': [('%()j', str(lists))]})
    assert api.asked == []
    assert '"title": "Title of the site"' in lists.read_text()
    links = ('urls', '%(url)s', 'title,urls', '{id,url}', '%()j', '%(formats.:.url)s')
    for what in links:
        api.answers = [done(api)]
        run(BLOCKED, download=True, simulate=True, print_to_file={'video': [(what, str(addresses))]})
    assert len(api.asked) == len(links)
    assert addresses.read_text().count(f'{api.base}/file') >= len(links)


def test_the_modes(api):
    with pytest.raises(DownloadError, match='not a bot'):
        run(BLOCKED, args={'mode': ['never']})
    api.answers = [done(api)]
    assert run(OWN, args={'mode': ['always']})['height'] == 720


def test_a_stream_that_has_not_started_is_not_fetched(api):
    with pytest.raises(DownloadError, match='begins'):
        class SoonIE(InfoExtractor):
            _VALID_URL = r'https?://site\.test/(?P<id>\w+)'

            def _real_extract(self, url):
                self.raise_no_formats('This live event begins in 2 hours', expected=True)
                return {'id': 'abc', 'title': 'Soon', 'formats': [], 'live_status': 'is_upcoming'}
        ydl = yt_dlp.YoutubeDL({'quiet': True}, auto_init=False)
        ydl.add_info_extractor(suprsonic.with_suprsonic(SoonIE)())
        ydl.extract_info('https://site.test/abc', download=False)
    assert api.asked == []


def test_yt_dlp_loads_it_for_the_sites_that_block_servers():
    from yt_dlp.extractor import youtube
    from yt_dlp.globals import plugin_ies_overrides
    names = {ie.__name__: [o.PLUGIN_NAME for o in overrides] for ie, overrides in plugin_ies_overrides.value.items()}
    for name in ('YoutubeIE', 'TikTokIE', 'InstagramIE', 'FacebookIE', 'TwitterIE', 'VimeoIE'):
        assert 'suprsonic' in names[name]
    assert youtube.YoutubeIE.ie_key() == 'Youtube'


def test_a_file_the_site_refuses_after_the_page_is_fetched_too(api, tmp_path):
    def own(*formats):
        return {'formats': [{'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'mp4a', 'format_id': path, 'url': f'{api.base}/{path}'}
                            for path in formats]}
    api.answers = [done(api)]
    info = run(own('403'), tmp_path, download=True)
    assert info['format_id'] == 'suprsonic-best' and (tmp_path / 'abc.mp4').read_bytes() == FILE
    assert info['title'] == 'Title of the site' and len(api.asked) == 1
    # The file that is about to be downloaded decides, not another one of the video.
    assert run(own('403', 'open'), tmp_path, download=True)['format_id'] == 'open'
    assert run(own('open', '403'), tmp_path, download=True, format='open')['format_id'] == 'open'
    assert len(api.asked) == 1


def test_a_file_is_asked_for_the_way_yt_dlp_asks(api, tmp_path):
    """TikTok gives a file only to who comes from the video's page, which yt-dlp is told once for all its files."""
    own = {'http_headers': {'Referer': 'https://site.test/abc'}, 'formats': [
        {'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'mp4a', 'format_id': 'own', 'url': f'{api.base}/from-the-page'}]}
    assert run(own, tmp_path, download=True)['format_id'] == 'own'
    assert (tmp_path / 'abc.mp4').read_bytes() == FILE and api.asked == []


def test_a_stand_in_for_the_file_is_not_the_video(api, tmp_path):
    """One of the two hosts TikTok names for a file of 2.9 MB gave 20 bytes, and yt-dlp calls that a finished download."""
    def own(*formats):
        return {'formats': [{'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'mp4a', 'filesize': 2_953_029, 'url': f'{api.base}/{path}'}
                            for path in formats]}
    # Another of the video's files comes whole, so it is taken and nothing is paid.
    info = run(own('open', 'stand-in-0', 'stand-in-1'), tmp_path, download=True)
    assert info['url'] == f'{api.base}/open' and (tmp_path / 'abc.mp4').read_bytes() == FILE
    assert api.asked == []
    # Without another, it is a refusal like any other.
    (tmp_path / 'abc.mp4').unlink()
    api.answers = [done(api)]
    assert run(own('stand-in-0', 'stand-in-1'), tmp_path, download=True)['format_id'] == 'suprsonic-best'
    assert (tmp_path / 'abc.mp4').read_bytes() == FILE and len(api.asked) == 1
    with pytest.raises(DownloadError, match='gave a stand-in of 20 bytes for its file. Not fetched through Suprsonic'):
        run(own('stand-in-0'), tmp_path, download=True, args={'max_credits': ['0']})


def test_downloads_that_start_together():
    """Every site keeps its own reader when several downloads are the first thing a program does, at the same moment."""
    program = """
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import yt_dlp
LINKS = {"https://www.youtube.com/watch?v=jNQXAC9IVRw": "Youtube", "https://www.tiktok.com/@a/video/6718335390845095173": "TikTok",
         "https://x.com/a/status/1845442658397049011": "Twitter", "https://vimeo.com/76979871": "Vimeo",
         "https://www.facebook.com/facebook/videos/10153231379946729/": "Facebook", "https://www.instagram.com/reel/Dgp13DsOpLr/": "Instagram"}
together = Barrier(len(LINKS))

def reader(link):
    together.wait()
    with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
        key = next(key for key, ie in ydl._ies.items() if ie.suitable(link))
        return ydl.get_info_extractor(key).IE_NAME.lower()

with ThreadPoolExecutor(len(LINKS)) as pool:
    print(all(name == f"{site.lower()}+suprsonic" for name, site in zip(pool.map(reader, LINKS), LINKS.values())))
"""
    runs = [subprocess.Popen([sys.executable, "-c", program], stdout=subprocess.PIPE, text=True) for _ in range(3)]
    assert [run.communicate(timeout=60)[0].strip() for run in runs] == ["True"] * 3


def test_a_second_thread_loading_plugins_leaves_yt_dlp_all_its_sites():
    """yt-dlp puts a copy of its list of sites in the list's place when it loads plugins. A thread that made its copy
    before another filled the list would leave every later download with almost none."""
    program = """
import threading
import yt_dlp
from yt_dlp import plugins
from yt_dlp.globals import extractors
copy, copied, go = plugins.merge_dicts, threading.Event(), threading.Event()

def merge_dicts(*lists):
    made = copy(*lists)
    if threading.current_thread() is late and lists[1] is extractors.value:
        copied.set()
        go.wait(8)
    return made

plugins.merge_dicts = merge_dicts
late = threading.Thread(target=plugins.load_all_plugins)
late.start()
copied.wait(8)
yt_dlp.YoutubeDL({'quiet': True})
go.set()
late.join()
print(len(yt_dlp.YoutubeDL({'quiet': True})._ies) > 1000)
"""
    assert subprocess.run([sys.executable, "-c", program], capture_output=True, text=True, timeout=60).stdout.strip() == "True"


def words(language='en', automatic=True, others=(), credits=1, **data):
    """What the API answers about a video's captions; no `language` is a video without them in the one asked for."""
    return 200, {'success': True, 'credits_used': credits, 'data': {
        'title': 'Title of the API', 'uploader': 'jawed', 'upload_date': '2005-04-24', 'duration_seconds': 19,
        'captions': {'language': language, 'automatic': automatic, 'lines': [
            {'start': 1.2, 'end': 3.36, 'text': 'here we are, in\nfront'}, {'start': 3725.32, 'end': 3727.97, 'text': 'of the elephants'}],
        } if language else None, 'captions_languages': list(others), **data}}


ONLY_CAPTIONS = {'download': True, 'skip_download': True, 'site': suprsonic.YoutubeIE}


def saved(tmp_path):
    return sorted(path.name for path in tmp_path.iterdir())


def test_a_run_that_saves_only_captions_gets_those_of_a_refused_video(api, tmp_path):
    api.answers = [words()]
    info = run(BLOCKED, tmp_path, writeautomaticsub=True, subtitleslangs=['en', 'en.*'], **ONLY_CAPTIONS)
    assert saved(tmp_path) == ['abc.en.vtt']
    assert (tmp_path / 'abc.en.vtt').read_text() == (
        'WEBVTT\n\n00:00:01.200 --> 00:00:03.360\nhere we are, in front\n\n01:02:05.320 --> 01:02:07.970\nof the elephants\n')
    assert len(api.asked) == 1 and api.asked[0]['path'] == '/v1/video/info'
    assert (api.asked[0]['captions'], api.asked[0]['caption_times']) == ('en', True)
    assert (info['title'], info['uploader'], info['upload_date']) == ('Title of the site', 'Someone', '20050424')


@pytest.mark.parametrize(('kind', 'holds'), [
    ('srt', '1\n00:00:01,200 --> 00:00:03,360\nhere we are, in front\n\n2\n01:02:05,320 --> '),
    ('json3', '{"wireMagic": "pb3", "events": [{"tStartMs": 1200, "dDurationMs": 2160, "segs": [{"utf8": "here we are, in'),
    ('ttml/best', 'WEBVTT'),
])
def test_the_kinds_of_caption_file(api, tmp_path, kind, holds):
    api.answers = [words()]
    run(BLOCKED, tmp_path, writeautomaticsub=True, subtitlesformat=kind, **ONLY_CAPTIONS)
    assert next(tmp_path.iterdir()).read_text().startswith(holds)


@pytest.mark.parametrize(('patterns', 'asked'), [
    (None, ['original']), (['all', '-live_chat'], ['original']), (['.*'], ['original']), (['en-orig', 'en'], ['en']),
    (['en-US', 'nl.*', 'zh-Hans'], ['en-US', 'nl', 'zh-Hans']), (['en-.*'], ['en']),
])
def test_the_languages_asked_for(patterns, asked):
    assert suprsonic.languages_asked(patterns) == asked


def test_a_language_is_saved_under_the_name_it_was_asked_by(api, tmp_path):
    api.answers = [words('en-US', automatic=False), words('nl')]
    run(BLOCKED, tmp_path, writesubtitles=True, writeautomaticsub=True, subtitleslangs=['en', 'nl.*'], **ONLY_CAPTIONS)
    assert saved(tmp_path) == ['abc.en.vtt', 'abc.nl.vtt']


def test_a_video_without_captions_is_asked_about_once_and_one_in_another_language_names_it(api, tmp_path, capsys):
    api.answers = [words(None, credits=0)]
    run(BLOCKED, tmp_path, writeautomaticsub=True, subtitleslangs=['en', 'nl'], quiet=False, **{
        name: value for name, value in ONLY_CAPTIONS.items()})
    assert len(api.asked) == 1 and 'this video has no captions, 0 credits' in capsys.readouterr().out
    api.answers = [words(None, others=['nl', 'de'])]
    run(BLOCKED, tmp_path, writeautomaticsub=True, subtitleslangs=['en'], quiet=False, **ONLY_CAPTIONS)
    assert 'no "en" captions. It has nl, de: choose with --sub-langs, 1 credit' in capsys.readouterr().out
    assert saved(tmp_path) == []


def test_captions_by_a_machine_are_not_passed_off_as_written_ones(api, tmp_path, capsys):
    api.answers = [words(automatic=True)]
    run(BLOCKED, tmp_path, writesubtitles=True, quiet=False, **ONLY_CAPTIONS)
    assert saved(tmp_path) == [] and '--write-auto-subs saves those' in capsys.readouterr().out


def test_captions_that_cannot_be_had_leave_the_refusal_standing(api, tmp_path, monkeypatch):
    api.answers = [refused(402, 'You are out of credits.', payment_url='https://suprsonic.ai/pay')]
    with pytest.raises(DownloadError, match='not a bot.*Not enough Suprsonic credits.*https://suprsonic.ai/plans'):
        run(BLOCKED, tmp_path, writeautomaticsub=True, **ONLY_CAPTIONS)
    monkeypatch.delenv('SUPRSONIC_API_KEY')
    with pytest.raises(DownloadError, match='not a bot.*its captions: set SUPRSONIC_API_KEY.*25 free credits, 1 a video'):
        run(BLOCKED, tmp_path, writeautomaticsub=True, **ONLY_CAPTIONS)


def test_a_video_that_is_saved_costs_what_it_did_unless_its_captions_are_asked_for_too(api, tmp_path):
    both = {'download': True, 'writeautomaticsub': True, 'site': suprsonic.YoutubeIE}
    api.answers = [done(api)]
    run(BLOCKED, tmp_path / 'one', **both)
    assert [asked['path'] for asked in api.asked] == ['/v1/video/download']
    api.answers = [words(), done(api)]
    run(BLOCKED, tmp_path / 'two', args={'captions': ['always']}, **both)
    assert saved(tmp_path / 'two') == ['abc.en.vtt', 'abc.mp4']
    api.answers = [refused(502, 'No words.'), done(api)]
    run(BLOCKED, tmp_path / 'three', args={'captions': ['always']}, **both)
    assert saved(tmp_path / 'three') == ['abc.mp4']


def test_captions_are_left_alone_where_nobody_asks_for_them_or_the_api_has_none(api, tmp_path):
    captions = {**ONLY_CAPTIONS, 'writeautomaticsub': True}
    run(BLOCKED, tmp_path, args={'captions': ['never']}, **captions)
    run(BLOCKED, tmp_path, **{**captions, 'site': suprsonic.VimeoIE})
    run(BLOCKED, tmp_path, **ONLY_CAPTIONS)
    run(BLOCKED, tmp_path, **captions, simulate=True)
    assert api.asked == []


def test_a_program_that_saves_the_details_first_finds_the_captions_listed_and_pays_when_it_takes_them(api, tmp_path, capsys):
    """What claude-video does for each video: its details to a file, then one of the captions named there, then the video."""
    details = {**ONLY_CAPTIONS, 'writeinfojson': True}
    run(BLOCKED, tmp_path, **details)
    kept = json.loads((tmp_path / 'abc.info.json').read_text())
    assert list(kept['automatic_captions']) == ['und-orig'] and api.asked == []

    def from_the_file(**params):
        with yt_dlp.YoutubeDL({'quiet': True, 'outtmpl': f'{tmp_path}/%(id)s.%(ext)s', **params}) as ydl:
            ydl.download_with_info_file(str(tmp_path / 'abc.info.json'))

    captions = {'skip_download': True, 'writeautomaticsub': True, 'subtitleslangs': ['-all', '^und\\-orig$'], 'subtitlesformat': 'vtt/best'}
    api.answers = [words()]
    from_the_file(**captions)
    assert (tmp_path / 'abc.und-orig.vtt').read_text().startswith('WEBVTT\n\n00:00:01.200 --> ')
    assert [(asked['path'], asked.get('captions')) for asked in api.asked] == [('/v1/video/info', 'original')]
    api.answers = [words(language=None, credits=0)]
    with pytest.raises(DownloadError):  # yt-dlp then tries the video's own address, which no test has
        from_the_file(**captions)
    assert 'this video has no captions' in capsys.readouterr().err
    api.answers = [done(api)]
    from_the_file(format='bv*[height<=720]+ba/b[height<=720]/bv+ba/b')
    assert (tmp_path / 'abc.mp4').read_bytes() == FILE and api.asked[-1]['quality'] == '720'


def test_a_program_that_prints_the_details_first_finds_the_captions_listed_too(api, tmp_path):
    """What OpenBot's read_video does: --dump-single-json, which also makes the file whose address it prints."""
    api.answers = [done(api)] * 3
    printed = {'simulate': True, 'dump_single_json': True, 'site': suprsonic.YoutubeIE}
    info = run(BLOCKED, tmp_path / 'printed', **printed)
    assert list(info['automatic_captions']) == ['und-orig'] and info['automatic_captions']['und-orig'][-1]['ext'] == 'vtt'
    assert [asked['path'] for asked in api.asked] == ['/v1/video/download']
    assert not run(BLOCKED, tmp_path / 'never', **printed, args={'captions': ['never']}).get('automatic_captions')
    assert not run(BLOCKED, tmp_path / 'saved', forcejson=True, site=suprsonic.YoutubeIE).get('automatic_captions')  # it saves the video as well


def test_a_setting_is_read_from_the_environment_where_a_program_passes_no_options_on(api, tmp_path, monkeypatch):
    monkeypatch.setenv('SUPRSONIC_QUALITY', '360')
    api.answers = [done(api)] * 2
    run(BLOCKED, tmp_path / 'machine')
    run(BLOCKED, tmp_path / 'run', args={'quality': ['480']})
    assert [asked['quality'] for asked in api.asked] == ['360', '480']


def test_captions_are_listed_only_where_a_video_is_refused_and_its_details_alone_are_saved(api, tmp_path):
    details = {**ONLY_CAPTIONS, 'writeinfojson': True}
    for name, native, given in (
            ('never', BLOCKED, {**details, 'args': {'captions': ['never']}}), ('vimeo', BLOCKED, {**details, 'site': suprsonic.VimeoIE}),
            ('own', OWN, details), ('dry', BLOCKED, {**details, 'simulate': True})):
        info = run(native, tmp_path / name, **given)
        assert not info.get('automatic_captions'), name
    assert api.asked == []


def own_captions(api, address):
    track = {'ext': 'vtt', 'url': f'{api.base}/api/timedtext?v=abc&lang=en&{address}'}
    return {**OWN, 'automatic_captions': {'en': [track]}}


def test_a_caption_file_the_site_gives_is_the_sites(api, tmp_path):
    run(own_captions(api, 'fmt=vtt'), tmp_path, writeautomaticsub=True, **ONLY_CAPTIONS)
    assert (tmp_path / 'abc.en.vtt').read_text() == 'WEBVTT from the site' and api.asked == []


def test_a_caption_file_refused_with_429_is_asked_for_and_a_translation_is_not(api, tmp_path):
    api.answers = [words()]
    run(own_captions(api, 'busy=1'), tmp_path, writeautomaticsub=True, **ONLY_CAPTIONS)
    assert 'of the elephants' in (tmp_path / 'abc.en.vtt').read_text() and len(api.asked) == 1
    with pytest.raises(DownloadError, match='HTTP Error 429'):
        run(own_captions(api, 'busy=1&tlang=nl'), tmp_path / 'two', writeautomaticsub=True, **ONLY_CAPTIONS)
    assert len(api.asked) == 1


def test_saved_key_file_is_read_when_env_is_unset(monkeypatch, tmp_path):
    monkeypatch.delenv('SUPRSONIC_API_KEY', raising=False)
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    key_file = tmp_path / 'suprsonic' / 'key'
    key_file.parent.mkdir(parents=True)
    key_file.write_text('omk_from_saved_key\n', encoding='utf-8')
    assert suprsonic.saved_key() == 'omk_from_saved_key'


def test_suprsonic_reason_surfaces_signed_pack_and_trial_urls_for_the_owner():
    msg = suprsonic.SuprsonicYoutubeIE._suprsonic_reason({
        'detail': 'Out of credits.',
        'payment_url': 'https://suprsonic.ai/api/subscription/pack-pay/SIGNED_PACK',
        'offers': [{'kind': 'trial', 'url': 'https://suprsonic.ai/api/subscription/plan-pay/SIGNED_TRIAL'}],
    })
    assert 'SIGNED_PACK' in msg and 'SIGNED_TRIAL' in msg


@pytest.mark.parametrize('args', [{}, {'via': ['download-video-action/1.0']}])
def test_automated_refusal_keeps_the_pack_but_no_account_details(api, args, monkeypatch):
    monkeypatch.setenv('CI', 'true')
    link = 'https://suprsonic.ai/api/subscription/pack-pay/SIGNED_PACK'
    api.answers = [refused(402, 'Confirm owner@example.test first.', payment_url=link, offers=[
        {'kind': 'credit_pack', 'id': 'starter_500', 'credits': 500, 'price_usd': 9, 'recurring': False, 'url': link},
        {'kind': 'trial', 'url': 'https://suprsonic.ai/api/subscription/plan-pay/SIGNED_TRIAL'}])]
    with pytest.raises(DownloadError) as caught:
        run(BLOCKED, quiet=False, args=args)
    said = str(caught.value)
    assert 'buy_pack=starter_500' in said and '500 credits for $9' in said
    assert 'SIGNED_' not in said and 'owner@example.test' not in said
    assert 'One MP4 takes 3 credits' in said and 'uvx yt-dlp-suprsonic' in said
    assert 'utm_source=' + ('download-video-action' if args else 'yt-dlp') in said


def test_estimated_list_resumes_at_first_missing_id_and_finishes_once(api, tmp_path, monkeypatch, capsys):
    import shlex

    import suprsonic_yt_dlp as planner

    refuse_like_youtube(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(planner, 'quote', lambda total, key: {
        'credits': 0, 'need': {'short': total, 'enough': False, 'credits': total},
    })
    monkeypatch.setattr(suprsonic, 'at_a_terminal', lambda: True)
    monkeypatch.setattr('builtins.input', lambda: 'r')
    archive = tmp_path / 'saved.txt'
    archive.write_text('youtube aqz-KE-bpKQ\n')
    batch = tmp_path / 'a list.txt'
    batch.write_text('https://youtu.be/aqz-KE-bpKQ\nhttps://youtu.be/jNQXAC9IVRw\nhttps://www.youtube.com/watch?v=jNQXAC9IVRw\n')
    args = ['-a', str(batch), '--download-archive', str(archive)]
    assert planner.main(args) == 0
    plan = capsys.readouterr().out
    assert '1 MP4 x 3' in plan and not api.asked
    cmd = shlex.split(plan.splitlines()[-1])
    api.answers = [refused(402, 'Too few credits.', payment_url='https://suprsonic.ai/pay'), done(api)]
    parsed = yt_dlp.parse_options(cmd[cmd.index('yt-dlp')+1:])
    with yt_dlp.YoutubeDL(parsed.ydl_opts) as ydl:
        assert ydl.download(parsed.urls) == 0
    assert len(api.asked) == 2 and api.asked[0]['url'] == api.asked[1]['url']
    assert 'jNQXAC9IVRw' in api.asked[0]['url']
    assert archive.read_text().splitlines() == ['youtube aqz-KE-bpKQ', 'youtube jNQXAC9IVRw']
    assert [file.read_bytes() for file in tmp_path.glob('*.mp4')] == [FILE]
    assert planner.main(args) == 0
    assert 'Nothing left' in capsys.readouterr().out
