"""Run the published entry point with real yt-dlp parsers and a local account service."""

import json
import shlex
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlparse

import pytest
import yt_dlp

import suprsonic_yt_dlp as planner

A = 'jNQXAC9IVRw'
B = 'aqz-KE-bpKQ'
LINK = 'https://suprsonic.ai/api/subscription/pack-pay/PRIVATE'


@pytest.fixture
def account(monkeypatch, tmp_path):
    class Service(BaseHTTPRequestHandler):
        requests: ClassVar[list] = []
        balance = 1
        status = 200
        fields: ClassVar[dict] = {}
        job: ClassVar[dict] = {}
        pack: ClassVar[dict] = {'kind': 'credit_pack', 'credits': 500, 'id': 'starter_500', 'recurring': False,
                'valid_months': 12, 'covers': True, 'price_usd': 9, 'url': LINK}

        def do_GET(self):
            self.requests.append((self.path, self.headers.get('Authorization'), self.headers.get('User-Agent')))
            need = int(parse_qs(urlparse(self.path).query)['need'][0])
            short = max(need - self.balance, 0)
            job = {'credits': need, 'short': short, 'enough': short == 0, 'offer': self.pack, **self.job}
            self.send_response(self.status)
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'data': {
                'email': 'private@example.test', 'credits': self.balance, 'need': job, **self.fields}}).encode())

        def log_message(self, format, *args):
            pass

    with HTTPServer(('127.0.0.1', 0), Service) as server:
        monkeypatch.setattr(planner, 'ACCOUNT', f'http://127.0.0.1:{server.server_port}/v1/account')
        monkeypatch.setenv('SUPRSONIC_API_KEY', 'omk_test')
        monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
        monkeypatch.delenv('SUPRSONIC_MAX_CREDITS', raising=False)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield Service
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.parametrize('audio,unit', [(True, 2), (False, 3)])
def test_resume_estimate_uses_real_ids_and_no_urls_leave(account, tmp_path, capsys, audio, unit):
    batch = tmp_path / "talks' & demos.txt"
    batch.write_text(f'\ufeff# Rights cleared\n; comment\nhttps://youtu.be/{A}\nhttps://www.youtube.com/watch?v={B}\n'
                     f'https://www.youtube.com/shorts/{B}\n', encoding='utf-8')
    archive = tmp_path / 'already saved.txt'
    archive.write_text(f'youtube {A}\nvimeo {B}\n')
    assert planner.main(['-a', str(batch), '--download-archive', str(archive)] + (['--audio'] if audio else [])) == 0
    said = capsys.readouterr().out
    assert 'Entries: 3. Repeats: 1. Unique videos in the archive: 1.' in said
    assert f'= {unit} credits at most' in said and f'Extra credits if every file needs Suprsonic: {unit-1}.' in said
    assert 'buy_pack=starter_500' in said and '$9 once' in said and '12 months' in said
    assert not any(part in said for part in ('omk_test', 'private@example', 'PRIVATE', A, B))
    assert account.requests == [(f'/v1/account?need={unit}', 'Bearer omk_test', f'yt-dlp-suprsonic/{planner.__version__}')]
    words = shlex.split(said.splitlines()[-1])
    options: dict[str, Any] = dict(yt_dlp.parse_options(words[words.index('yt-dlp')+1:]).ydl_opts)
    assert options['download_archive'] == str(archive) and options['noplaylist']
    assert f'--batch-file={batch}' in words
    assert options['extractor_args']['suprsonic']['max_credits'] == [str(unit)]
    assert options['extractor_args']['suprsonic']['wait_for_credits'] == ['1']
    assert (options['format'] == 'bestaudio') is audio
    assert archive.read_text() == f'youtube {A}\nvimeo {B}\n'
    archive.write_text(f'youtube {A}\nyoutube {B}\n')
    assert planner.main(['-a', str(batch), '--download-archive', str(archive)]) == 0
    assert 'Nothing left' in capsys.readouterr().out and len(account.requests) == 1


@pytest.mark.parametrize('link', ['https://youtube.com/playlist?list=PLabcdefghij', 'https://site.test/private',
                                  f'https://youtu.be/{A}?list=PLabcdefghij'])
def test_unknown_entries_never_create_a_partial_quote(account, tmp_path, capsys, link):
    batch = tmp_path / 'list'
    batch.write_text(f'https://youtu.be/{A}\n{link}\n')
    with pytest.raises(SystemExit) as exc:
        planner.main(['-a', str(batch)])
    assert exc.value.code == 2 and not account.requests
    said = capsys.readouterr().err
    assert 'Entry 2' in said and link not in said


def test_local_estimate_and_run_cap_do_not_solicit_payment(account, tmp_path, capsys, monkeypatch):
    monkeypatch.delenv('SUPRSONIC_API_KEY')
    assert planner.main(['--count', '12']) == 0
    assert '36 credits at most' in capsys.readouterr().out
    batch = tmp_path / 'links'
    batch.write_text(f'https://youtu.be/{A}\n')
    monkeypatch.setenv('SUPRSONIC_API_KEY', 'omk_test')
    monkeypatch.setenv('SUPRSONIC_MAX_CREDITS', '1')
    assert planner.main(['-a', str(batch)]) == 0
    said = capsys.readouterr().out
    assert 'max_credits=1' in said and 'buy_pack=' not in said and 'links.mp4.archive' in said
    assert not (tmp_path / 'links.mp4.archive').exists() and not account.requests


@pytest.mark.parametrize('fields,job,message', [
    ({}, {'reason': 'key_budget', 'remaining_budget': 2}, 'key budget'),
    ({'welcome_credits': {'status': 'confirm_email'}}, {}, 'Confirm your email'),
    ({'welcome_credits': {'status': 'held'}}, {}, 'status of your free'),
    ({'billing_action_required': True}, {}, 'billing status'),
    ({}, {'offer': {'covers': False}}, 'No single pack'),
    ({}, {'offer': None}, 'available options'),
])
def test_other_account_actions_take_precedence(account, capsys, fields, job, message):
    account.fields, account.job = fields, job
    assert planner.main(['--count', '12']) == 0
    said = capsys.readouterr().out
    assert message in said and 'buy_pack=' not in said and 'PRIVATE' not in said


def test_enough_or_insufficient_pack_never_sells(account, capsys):
    account.balance = 12
    assert planner.main(['--count', '4']) == 0
    said = capsys.readouterr().out
    assert 'entire estimate' in said and 'buy_pack=' not in said
    assert planner.main(['--count', '200']) == 0
    assert 'buy_pack=' not in capsys.readouterr().out


@pytest.mark.parametrize('status,job', [(401, {}), (503, {}), (200, {'credits': 33}), (200, {'short': 0})])
def test_failed_account_never_leaks_a_url_or_claims_coverage(account, capsys, status, job):
    account.status, account.job = status, job
    assert planner.main(['--count', '4']) == 1
    out, err = capsys.readouterr()
    assert err and '12 credits at most' in out
    assert all(t not in out + err for t in ['omk_test', 'PRIVATE', 'buy_pack=', 'entire estimate', 'private@example'])


@pytest.mark.parametrize('terminal,stdout', [(True, False), (False, True), (True, True)])
def test_large_quote_private_only_in_own_terminal(account, capsys, monkeypatch, terminal, stdout):
    account.pack.update(credits=2500, id='growth', price_usd=29)
    monkeypatch.setattr(planner, 'at_a_terminal', lambda: terminal)
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: stdout)
    assert planner.main(['--count', '250']) == 0
    out = capsys.readouterr().out
    assert '$29 once buys 2,500' in out and 'needs Suprsonic: 749.' in out
    assert (LINK in out) == (terminal and stdout)
    assert ('buy_pack=growth' in out) != (terminal and stdout)
