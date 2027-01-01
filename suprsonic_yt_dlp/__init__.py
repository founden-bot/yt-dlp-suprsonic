"""Price a yt-dlp list without fetching media or sending the list to Suprsonic."""

import argparse
import json
import os
import shlex
import shutil
import sys
import urllib.error
import urllib.request
from http.client import HTTPException
from pathlib import Path

from yt_dlp import YoutubeDL
from yt_dlp.extractor.youtube import YoutubeIE
from yt_dlp.utils import int_or_none, make_archive_id, read_batch_urls

from yt_dlp_plugins.extractor.suprsonic import (
    AUDIO,
    CREDITS,
    KEY_PAGE,
    __version__,
    at_a_terminal,
    public_credit_link,
    saved_key,
)

ACCOUNT = 'https://suprsonic.ai/v1/account'


def remaining(batch: Path, archive: Path) -> int:
    """Use yt-dlp's URL parser and archive IDs. A playlist, redirect or carousel can expand to several files."""
    if batch.resolve() == archive.resolve() or (archive.exists() and batch.samefile(archive)):
        raise ValueError('Choose a download archive separate from the list.')
    with batch.open(encoding='utf-8-sig') as source:
        links = read_batch_urls(source)
    videos = set()
    for index, link in enumerate(links, 1):
        video = YoutubeIE.get_temp_id(link) if YoutubeIE.suitable(link) else None
        if not video:
            raise ValueError(f'Entry {index} needs an individual YouTube video link. '
                             'For playlists or other sites, use --count with the number of files still needed.')
        videos.add(video)
    with YoutubeDL({'quiet': True, 'download_archive': str(archive)}, auto_init=False) as ydl:
        extractor = ydl.get_info_extractor(YoutubeIE.ie_key())
        saved = sum(make_archive_id(extractor, vid) in ydl.archive for vid in videos)
    print(f'Entries: {len(links):,}. Repeats: {len(links) - len(videos):,}. Unique videos in the archive: {saved:,}.')
    return len(videos) - saved


def quote(need: int, key: str) -> dict:
    request = urllib.request.Request(f'{ACCOUNT}?need={need}', headers={'User-Agent': f'yt-dlp-suprsonic/{__version__}'})
    request.add_unredirected_header('Authorization', f'Bearer {key}')
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.load(response)
    data = payload.get('data')
    job = data.get('need')
    credits = data.get('credits')
    if (payload.get('success') is not True or type(credits) is not int or job.get('credits') != need
            or job.get('short') != max(0, need - credits)
            or job.get('enough') is not (credits >= need and job.get('reason') != 'key_budget')):
        raise ValueError('Inconsistent account quote')
    return data


def explain(data: dict, unit: int) -> None:
    job = data['need']
    available = data['credits']
    print(f'Account credits: {available:,}.')
    if job.get('reason') == 'key_budget':
        print('The API key budget limits this run. Check its limit with the key owner before buying credits.')
    elif data.get('billing_action_required'):
        print('Check your billing status in the Suprsonic dashboard before continuing.')
    elif data.get('welcome_credits'):
        if data['welcome_credits'].get('status') == 'confirm_email':
            print('Confirm your email for free credits, then check again.')
        else:
            print('Check the status of your free credits in the Suprsonic dashboard.')
    elif job['enough']:
        print('Your credits cover the entire estimate.')
    else:
        print(f'Files covered at this rate: {max(0, available) // unit:,}.')
        print(f'Extra credits if every file needs Suprsonic: {job["short"]:,}.')
        offer = job.get('offer') or {}
        if offer.get('covers') is False:
            print('No single pack covers that gap. Try a smaller batch.')
        elif (offer.get('covers') is True and offer.get('kind') == 'credit_pack' and offer.get('recurring') is False
              and offer.get('id') and offer.get('url') and offer.get('credits', 0) >= job['short']
              and offer.get('price_usd') and offer.get('valid_months')):
            print(f'${offer["price_usd"]:,} once buys {offer["credits"]:,} credits for {offer["valid_months"]} months. '
                  'Review in your browser if needed.')
            if at_a_terminal() and sys.stdout.isatty() and offer['url'].startswith('https://suprsonic.ai/'):
                print('Private link for this account:', offer['url'])
            else:
                print('Sign in as the key owner:', public_credit_link(offer, 'yt-dlp'))
        else:
            print('Check the available options in your Suprsonic dashboard.')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Free credit estimate only. No downloads or purchases.')
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('-a', '--batch-file', type=Path, help='Local file with one individual YouTube video per line')
    source.add_argument('--count', type=int, help='Number of files still needed on any supported site')
    parser.add_argument('--download-archive', type=Path, help='Use the same archive as yt-dlp for this format')
    parser.add_argument('--audio', action='store_true', help='Price audio only (-f bestaudio)')
    args = parser.parse_args(argv)
    wanted = AUDIO if args.audio else 'mp4'
    unit = CREDITS[wanted]
    batch = args.batch_file
    if batch is not None:
        archive = args.download_archive or Path(f'{batch}.{wanted}.archive')
        if any(str(p) == '-' or not str(p).isprintable() for p in (batch, archive)):
            parser.error('Use local file names without control characters.')
        try:
            count = remaining(batch, archive)
        except (OSError, UnicodeError):
            parser.error('Could not read the batch file or archive. Check the paths, permissions and UTF-8 encoding.')
        except ValueError as exc:
            parser.error(str(exc))
    else:
        if args.download_archive or args.count < 0:
            parser.error('--count takes the number of remaining files without an archive.')
        count = args.count
    if not count:
        print('Nothing left to download. No account check needed.')
        return 0
    total = unit * count
    print(f'{count:,} {wanted.upper()} x {unit} credits = {total:,} credits at most. '
          'Files yt-dlp gets on its own cost nothing.')
    limit = int_or_none(os.getenv('SUPRSONIC_MAX_CREDITS'))
    key = (os.getenv('SUPRSONIC_API_KEY') or '').strip() or saved_key()
    result = 0
    if limit is not None and limit < total:
        print(f'SUPRSONIC_MAX_CREDITS={limit} limits this run. Buying credits cannot raise that limit.')
    elif not key:
        print('For a balance check, run "uvx suprsonic login" or set SUPRSONIC_API_KEY from', KEY_PAGE.format('yt-dlp'))
    else:
        try:
            explain(quote(total, key), unit)
        except urllib.error.HTTPError as error:
            print('Check your API key.' if error.code in (401, 403) else 'Account check failed. Try again later.', file=sys.stderr)
            result = 1
        except (OSError, HTTPException, AttributeError, KeyError, TypeError, ValueError):
            print('Could not verify the account quote. Check the balance before downloading.', file=sys.stderr)
            result = 1
    if batch is not None and not result:
        command = ['uvx', '--with', 'yt-dlp-suprsonic', 'yt-dlp'] if shutil.which('uvx') else ['yt-dlp']
        if args.audio:
            command.extend(['-f', 'bestaudio'])
        cap = min(total, limit) if limit is not None else total
        command.extend(['--ignore-config', '--no-playlist', f'--batch-file={batch}', f'--download-archive={archive}',
                        '--extractor-args', f'suprsonic:background=1;wait_for_credits=1;max_credits={cap}'])
        print('To start or resume separately in a POSIX shell, run:\n' + shlex.join(command))
    return result
