import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';
import { Gauge, Trend } from 'k6/metrics';

const origin = __ENV.BASE_URL;
if (!/^https?:\/\/[^/?#@]+$/.test(origin || '')) {
    throw new Error('BASE_URL must be an HTTP origin');
}

const profiles = {
    smoke: { start: 20, end: 20, duration: '5s' },
    warm: { start: 50, end: 50, duration: '30s' },
    preview: { start: 100, end: 100, duration: '30s' },
    steady: { start: 50, end: 50, duration: `${__ENV.STEADY_SECONDS || 300}s` },
    ramp: { start: 1, end: 2000, duration: '20m' },
};
const profile = profiles[__ENV.PROFILE];
if (!profile) {
    throw new Error('PROFILE must be smoke, warm, preview, steady, or ramp');
}

const route = '/api/v1/chirps';
const mixedTraffic = [
    ['latest', 50],
    ['older', 20],
    ['previous', 10],
    ['detail', 20],
];
const loadStart = new Gauge('chirper_load_start_ms');
const latency = new Trend('chirper_latency_ms', true);

export const options = {
    scenarios: Object.fromEntries(mixedTraffic.map(([operation, share]) => [operation, {
        executor: 'ramping-arrival-rate',
        exec: operation,
        timeUnit: '100s',
        startRate: profile.start * share,
        stages: [{ duration: profile.duration, target: profile.end * share }],
        preAllocatedVUs: 2 * share,
        maxVUs: 15 * share,
        gracefulStop: '5s',
    }])),
    maxRedirects: 0,
    thresholds: __ENV.PROFILE === 'warm' ? { checks: ['rate==1'], dropped_iterations: ['count==0'] } : {},
};

function get(path, name) {
    return http.get(origin + path, {
        headers: { Accept: 'application/json', 'Accept-Encoding': 'gzip' },
        timeout: '5s',
        tags: { name },
    });
}

function body(response) {
    if (response.status !== 200 || !(response.headers['Content-Type'] || '').startsWith('application/json')) {
        return null;
    }
    try {
        return response.json();
    } catch (_) {
        return null;
    }
}

function gzip(response) {
    const vary = response.headers.Vary || '';
    return (response.headers['Content-Encoding'] || '').toLowerCase() === 'gzip'
        && String(vary).toLowerCase().split(',').some(value => value.trim() === 'accept-encoding');
}

function chirp(record) {
    return record && Number.isInteger(record.id) && typeof record.text === 'string'
        && record.author && record.author_id === record.author.id;
}

function feed(record, page) {
    return record && record.current_page === page && record.per_page === 50 && record.total === 200
        && Array.isArray(record.data) && record.data.length === 50 && record.data.every(chirp);
}

function pageLink(value, page) {
    const path = `${route}?page=${page}`;
    return value === path || value === origin + path ? path : null;
}

export function setup() {
    const firstResponse = get(route, 'preflight first page');
    const first = body(firstResponse);
    if (!gzip(firstResponse) || !feed(first, 1) || !pageLink(first.next_page_url, 2)) {
        throw new Error('Expected a seeded, compressed first page with a valid next link');
    }
    const next = pageLink(first.next_page_url, 2);
    const secondResponse = get(next, 'preflight second page');
    const second = body(secondResponse);
    if (!gzip(secondResponse) || !feed(second, 2) || !pageLink(second.prev_page_url, 1)) {
        throw new Error('Expected a seeded, compressed second page with a valid previous link');
    }
    return {
        next,
        previous: pageLink(second.prev_page_url, 1),
        ids: [...first.data, ...second.data].map(record => record.id),
    };
}

function measure(path, name, validate) {
    if (exec.scenario.iterationInTest === 0) {
        loadStart.add(exec.scenario.startTime);
    }
    const response = get(path, name);
    const valid = check(response, {
        'correct compressed response': result => gzip(result) && validate(body(result)),
    });
    const outcome = response.status !== 200 ? 'http_failure' : (valid ? 'ok' : 'check_failure');
    latency.add(response.timings.duration, { outcome });
}

export function latest() {
    measure(route, `GET ${route}`, record => feed(record, 1));
}

export function older(fixture) {
    measure(fixture.next, `GET ${route}?page=next`, record => feed(record, 2));
}

export function previous(fixture) {
    measure(fixture.previous, `GET ${route}?page=previous`, record => feed(record, 1));
}

export function detail(fixture) {
    const iteration = exec.scenario.iterationInTest;
    const pool = iteration % 5 < 4 ? 20 : fixture.ids.length;
    const id = fixture.ids[Math.floor(iteration / 5) % pool];
    measure(`${route}/${id}`, `GET ${route}/{id}`, record => chirp(record) && record.id === id);
}
