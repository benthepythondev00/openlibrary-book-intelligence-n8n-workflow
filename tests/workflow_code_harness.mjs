import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'openlibrary-book-watch.json'), 'utf8')
);
const detectNode = workflow.nodes.find((item) => item.name === 'Detect work changes');
const splitNode = workflow.nodes.find((item) => item.name === 'Split watch searches');
assert.ok(detectNode, 'workflow must contain the Detect work changes Code node');
assert.ok(splitNode, 'workflow must contain the Split watch searches Code node');
const detectCode = detectNode.parameters.jsCode;
const splitCode = splitNode.parameters.jsCode;
const sampleRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);

const settings = {
  searches: 'author:George Orwell',
  maxResults: 5,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};
const request = {
  json: {
    searchType: 'author',
    searchQuery: 'George Orwell',
    watchKey: 'author|george orwell|language=|from=|to=|hasFulltext=false',
  },
};

function runSplit(config) {
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$', splitCode);
  return fn($);
}

function runDetect(input, staticData, config = settings, requests = [request]) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    if (name === 'Set watch settings') return { first: () => ({ json: config }) };
    if (name === 'Split watch searches') return { all: () => requests };
    throw new Error(`unexpected node lookup: ${name}`);
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', detectCode);
  return fn($input, $getWorkflowStaticData, $);
}

// Split node parses typed searches, options, aliases and duplicates.
const split = runSplit({
  searches: 'author:Ursula K. Le Guin; subject:science fiction|language=eng|from=2000|hasFulltext=true\nauthor:Ursula K. Le Guin',
  maxResults: 7,
  slackWebhookUrl: settings.slackWebhookUrl,
});
assert.equal(split.length, 2);
assert.deepEqual(split[0].json.actorInput, {
  searchType: 'author',
  searchQuery: 'Ursula K. Le Guin',
  maxResults: 7,
});
assert.deepEqual(split[1].json.actorInput, {
  searchType: 'subject',
  searchQuery: 'science fiction',
  maxResults: 7,
  language: 'eng',
  publishYearStart: 2000,
  hasFulltext: true,
});
assert.equal(split[1].json.watchKey, 'subject|science fiction|language=eng|from=2000|to=|hasFulltext=true');
assert.equal(split[0].json.slackWebhookUrl, settings.slackWebhookUrl);

const plain = runSplit({ searches: 'the hobbit\ntitle:Dune\nisbn:9780451524935|lang=eng|from=1937|to=2026|fulltext=no', maxResults: 3 });
assert.equal(plain.length, 3);
assert.equal(plain[0].json.actorInput.searchType, 'query');
assert.equal(plain[1].json.actorInput.searchType, 'title');
assert.equal(plain[2].json.actorInput.searchType, 'isbn');
assert.equal(plain[2].json.actorInput.language, 'eng');
assert.equal(plain[2].json.actorInput.publishYearStart, 1937);
assert.equal(plain[2].json.actorInput.publishYearEnd, 2026);
assert.equal('hasFulltext' in plain[2].json.actorInput, false);

assert.throws(() => runSplit({ searches: '  ;\n ', maxResults: 5 }), /at least one search/i);
assert.throws(() => runSplit({ searches: 'author:', maxResults: 5 }), /query/i);
assert.throws(() => runSplit({ searches: `query:${'a'.repeat(201)}`, maxResults: 5 }), /200 characters/i);
assert.throws(() => runSplit({ searches: 'author:a|from=999', maxResults: 5 }), /four digit year/i);
assert.throws(() => runSplit({ searches: 'author:a|from=2026|to=2000', maxResults: 5 }), /less than or equal/i);
assert.throws(() => runSplit({ searches: 'author:a|sort=rating', maxResults: 5 }), /Unknown search option/i);
assert.throws(() => runSplit({ searches: 'author:a|hasFulltext=maybe', maxResults: 5 }), /true or false/i);
assert.throws(() => runSplit({ searches: 'author:a|language', maxResults: 5 }), /key=value/i);
assert.throws(
  () => runSplit({ searches: Array.from({ length: 21 }, (_, i) => `query:book ${i}`).join(';'), maxResults: 5 }),
  /At most 20 searches/i
);

// First run: every returned book is new, ranked by ratings count, with real facts.
const state = {};
let out = runDetect([sampleRows], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 5);
assert.equal(out[0].json.new_count, 5);
assert.equal(out[0].json.updated_count, 0);
assert.equal(out[0].json.subject, 'Open Library book monitor: 5 new');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.books[0].title, 'Animal Farm');
assert.equal(out[0].json.books[0].work_key, '/works/OL1168007W');
assert.equal(out[0].json.books[0].ratings_count, 639);
assert.equal(out[0].json.books[0].change_type, 'new');
assert.ok(out[0].json.digest.includes('1. Animal Farm by George Orwell (new)'));
assert.ok(out[0].json.digest.includes('author George Orwell | 1945 | 663 editions | 4.18 avg from 639 ratings'));
assert.ok(out[0].json.digest.includes('subjects: '));
assert.ok(out[0].json.digest.includes('cover: https://covers.openlibrary.org/b/id/11261770-M.jpg'));
assert.ok(out[0].json.digest.includes('https://openlibrary.org/works/OL1168007W'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/openlibrary-book-intelligence'));
assert.equal(Object.keys(state.openLibraryBooksSeen).length, 5);
const firstKey = 'author|george orwell|language=|from=|to=|hasFulltext=false||/works/OL1168007W';
assert.ok(state.openLibraryBooksSeen[firstKey].first_seen);
assert.ok(state.openLibraryBooksSeen[firstKey].last_seen);

// Second run with the same rows returns no items, so Slack and Sheets are skipped.
assert.deepEqual(runDetect([sampleRows], state), []);

// Edition, rating, reader and full-text changes are reported with deltas.
const grown = sampleRows.map((row, index) => (
  index === 0 ? { ...row, edition_count: 740, ratings_average: 4.32, ratings_count: 495, want_to_read_count: 8000 } : row
));
out = runDetect([grown], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.updated_count, 1);
assert.equal(out[0].json.subject, 'Open Library book monitor: 1 updated');
assert.equal(out[0].json.books[0].change_type, 'updated');
assert.deepEqual(
  out[0].json.books[0].changed_fields,
  ['edition_count', 'ratings_average', 'ratings_count', 'want_to_read_count']
);
assert.equal(out[0].json.books[0].edition_delta, 3);
assert.equal(out[0].json.books[0].ratings_count_delta, 14);
assert.equal(out[0].json.books[0].want_to_read_delta, 76);
assert.equal(out[0].json.books[0].previous.edition_count, 737);
assert.equal(out[0].json.books[0].previous.ratings_average, 4.3097715);
assert.equal(out[0].json.books[0].previous.want_to_read_count, 7924);
assert.ok(
  out[0].json.digest.includes(
    '1984 by George Orwell (updated: edition_count 737 -> 740; rating 4.31 from 481 -> 4.32 from 495; want_to_read 7924 -> 8000)'
  )
);
assert.deepEqual(runDetect([grown], state), []);

// Full-text and public scan flags, subjects and the cover URL are tracked.
const flagged = grown.map((row, index) => (
  index === 0 ? {
    ...row,
    has_fulltext: false,
    public_scan: true,
    subjects: ['futurology', 'censorship', 'surveillance'],
  } : row
));
out = runDetect([flagged], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.books[0].change_type, 'updated');
assert.deepEqual(
  out[0].json.books[0].changed_fields,
  ['has_fulltext', 'public_scan', 'subjects']
);
assert.equal(out[0].json.books[0].previous.has_fulltext, true);
assert.equal(out[0].json.books[0].previous.public_scan, false);
assert.ok(out[0].json.digest.includes('has_fulltext true -> false'));
assert.ok(out[0].json.digest.includes('updated: has_fulltext true -> false; public_scan, subjects'));
assert.deepEqual(runDetect([flagged], state), []);

// Empty markers, empty responses and malformed rows are ignored.
assert.deepEqual(runDetect([{ status: 'no_results' }], {}), []);
assert.deepEqual(runDetect([], {}), []);
assert.deepEqual(runDetect([[{ title: 'No work key' }]], {}), []);

// A single object response and URL-only work key are accepted.
const urlOnly = { ...sampleRows[0], key: '', open_library_url: 'https://openlibrary.org/works/OL1168007W' };
out = runDetect([urlOnly], {});
assert.equal(out.length, 1);
assert.equal(out[0].json.new_count, 1);
assert.equal(out[0].json.books[0].work_key, '/works/OL1168007W');

// Two searches keep separate scopes and fall back to the request query.
const multiState = {};
const multi = runDetect(
  [
    [{ ...sampleRows[0], title: 'First' }],
    [{ ...sampleRows[0], title: 'Second' }],
  ],
  multiState,
  { ...settings, searches: 'author:George Orwell; subject:dystopia' },
  [
    { json: { searchType: 'author', searchQuery: 'George Orwell', watchKey: 'author|george orwell|language=|from=|to=|hasFulltext=false' } },
    { json: { searchType: 'subject', searchQuery: 'dystopia', watchKey: 'subject|dystopia|language=|from=|to=|hasFulltext=false' } },
  ]
);
assert.equal(multi.length, 1);
assert.equal(multi[0].json.count, 2);
assert.equal(multi[0].json.books[0].search, 'George Orwell');
assert.equal(multi[0].json.books[1].search, 'dystopia');
assert.notEqual(multi[0].json.books[0].watch_key, multi[0].json.books[1].watch_key);

// State entries older than 90 days are pruned.
const stale = Date.now() - 100 * 24 * 60 * 60 * 1000;
const staleState = {
  openLibraryBooksSeen: {
    'old||/works/OL1W': { work_key: '/works/OL1W', title: 'Old', last_seen: new Date(stale).toISOString() },
  },
};
out = runDetect([sampleRows[0]], staleState);
assert.equal(out.length, 1);
assert.ok(!('old||/works/OL1W' in staleState.openLibraryBooksSeen));
assert.ok('author|george orwell|language=|from=|to=|hasFulltext=false||/works/OL1168083W' in staleState.openLibraryBooksSeen);

console.log('workflow code harness: all checks passed');
