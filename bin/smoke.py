#!/usr/bin/env python3
import argparse
from datetime import datetime
import gzip
import json
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


PATH = '/api/v1/chirps'
TIMESTAMP = '2026-01-01T00:00:00.000000Z'


def get(origin, path, status=200):
    request = Request(origin + path, headers={'Accept': 'application/json', 'Accept-Encoding': 'gzip'})
    try:
        response = urlopen(request, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        assert response.status == status, (path, response.status, response.read()[:300])
        data = response.read()
        headers = response.headers
        if status == 200:
            assert headers.get('Content-Encoding') == 'gzip', (path, headers)
            vary = ','.join(headers.get_all('Vary', [])).lower().split(',')
            assert 'accept-encoding' in (value.strip() for value in vary), (path, headers)
        if headers.get('Content-Encoding') == 'gzip':
            data = gzip.decompress(data)
        assert headers.get_content_type() == 'application/json', (path, headers)
        return json.loads(data)


def page_link(url):
    if url is None:
        return None
    parts = urlsplit(url)
    return parts.path + (f'?{parts.query}' if parts.query else '')


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def expected_chirp(identifier, text=None):
    author = (identifier - 1) % 10 + 1
    return {
        'id': identifier,
        'text': text or f'Chirp {identifier}',
        'author_id': author,
        'created_at': TIMESTAMP,
        'updated_at': TIMESTAMP,
        'author': {'id': author, 'username': f'author{author}', 'created_at': TIMESTAMP, 'updated_at': TIMESTAMP},
    }


def check_chirp(record, identifier, text=None):
    for fields in (record, record['author']):
        for field in ('created_at', 'updated_at'):
            fields[field] = timestamp(fields[field])
    expected = expected_chirp(identifier, text)
    assert record == expected, (record, expected)
    return record


def verify(origin):
    records = []
    for page in range(1, 5):
        feed = get(origin, PATH if page == 1 else f'{PATH}?page={page}')
        assert len(feed['data']) == 50, feed
        expected = {
            'current_page': page, 'per_page': 50, 'total': 200, 'last_page': 4,
            'from': (page - 1) * 50 + 1, 'to': page * 50,
            'next_page_url': f'{PATH}?page={page + 1}' if page < 4 else None,
            'prev_page_url': f'{PATH}?page={page - 1}' if page > 1 else None,
            'first_page_url': f'{PATH}?page=1', 'last_page_url': f'{PATH}?page=4', 'path': PATH,
        }
        for field, value in expected.items():
            actual = page_link(feed[field]) if field.endswith('_url') or field == 'path' else feed[field]
            assert actual == value, (page, field, actual, value)
        links = [(page_link(link['url']), link['label'], link['active']) for link in feed['links']]
        expected_links = [(expected['prev_page_url'], '&laquo; Previous', False)]
        expected_links.extend((f'{PATH}?page={number}', str(number), number == page) for number in range(1, 5))
        expected_links.append((expected['next_page_url'], 'Next &raquo;', False))
        assert links == expected_links, (page, links, expected_links)
        for position, row in enumerate(feed['data'], expected['from']):
            records.append(check_chirp(row, 201 - position))

    for identifier in range(1, 201):
        detail = get(origin, f'{PATH}/{identifier}')
        assert check_chirp(detail, identifier) == records[200 - identifier]
    get(origin, f'{PATH}/201', status=404)
    print(f'{origin} verified four feed pages, 200 details, and a missing ID', flush=True)

def wait(origin):
    deadline = time.monotonic() + 60
    while True:
        try:
            get(origin, PATH)
            return
        except (OSError, AssertionError, ValueError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['wait', 'verify', 'freshness'])
    parser.add_argument('origin')
    args = parser.parse_args()
    if args.action == 'wait':
        wait(args.origin)
    elif args.action == 'verify':
        verify(args.origin)
    else:
        for _ in range(8):
            record = get(args.origin, f'{PATH}/1')
            check_chirp(record, 1, 'Fresh from MariaDB')


if __name__ == '__main__':
    main()
