import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import test from 'node:test';
import {
  YOUTUBE_ID_RE,
  pickFirstLiveVideo,
  thumbnailUrls,
  renderHomeFeaturedHtml,
  renderSeriesCardHtml,
  escapeHtml,
  validateVideos,
} from '../js/videos-render.mjs';

const read = (rel) => readFile(new URL(rel, import.meta.url), 'utf8');

test('videos.json has valid 11-char YouTube IDs on live entries and no fake media on coming entries', async () => {
  const videos = validateVideos(JSON.parse(await read('../data/videos.json')));
  assert.equal(videos.length, 4);
  const live = videos.filter((v) => v.status === 'live');
  assert.deepEqual(videos.map(v=>v.n), [1,2,3,4]);
  assert.deepEqual(live.map(v=>v.youtube), ['-9kOOkTFG2M','UohiD6ybk1A','AiOk5tTnWr4']);
  for (const v of live) {
    assert.match(v.youtube, YOUTUBE_ID_RE, `Invalid YouTube ID for video ${v.n}`);
  }
  for (const v of videos.filter((x) => x.status === 'coming')) {
    assert.equal(v.youtube, undefined, `Coming video ${v.n} must not have a YouTube ID`);
    assert.equal(v.length, undefined, `Coming video ${v.n} must not have a fake length`);
  }
});

test('series cards and the Part 1 home feature use click-to-load facades', async () => {
  const videos = validateVideos(JSON.parse(await read('../data/videos.json')));
  const firstLive = pickFirstLiveVideo(videos);
  const homeHtml = renderHomeFeaturedHtml(firstLive);
  assert.ok(homeHtml.includes('Watch: What is NeuroOS? (2 min)'));
  assert.ok(homeHtml.includes(firstLive.summary));
  assert.ok(homeHtml.includes('href="videos.html"'));
  assert.ok(homeHtml.includes('See the full series'));
  assert.ok(homeHtml.includes(`https://i.ytimg.com/vi_webp/${firstLive.youtube}/maxresdefault.webp`));
  assert.ok(!homeHtml.includes('youtube-nocookie.com'), 'iframe must only load on click');

  for (const v of videos) {
    const cardHtml = renderSeriesCardHtml(v);
    assert.ok(cardHtml.includes(`Part ${v.n}`), `Missing number for video ${v.n}`);
    assert.ok(cardHtml.includes(escapeHtml(v.title)), `Missing title for video ${v.n}`);
    assert.ok(cardHtml.includes(escapeHtml(v.summary)), `Missing summary for video ${v.n}`);
    if (v.status === 'live') {
      assert.ok(cardHtml.includes(`https://i.ytimg.com/vi_webp/${v.youtube}/maxresdefault.webp`));
      if (v.length) assert.ok(cardHtml.includes(v.length));
      assert.ok(cardHtml.includes(`aria-label="Play ${escapeHtml(v.title)}"`));
      assert.ok(!cardHtml.includes('<iframe'));
    } else {
      assert.ok(cardHtml.includes('Coming soon'));
      assert.ok(!cardHtml.includes('i.ytimg.com'), 'Coming card must not show fake thumbnail');
    }
  }
});

test('thumbnails prefer high resolution before older JPEG sizes', () => {
  assert.deepEqual(thumbnailUrls('UohiD6ybk1A'), [
    'https://i.ytimg.com/vi_webp/UohiD6ybk1A/maxresdefault.webp',
    'https://i.ytimg.com/vi/UohiD6ybk1A/maxresdefault.jpg',
    'https://i.ytimg.com/vi/UohiD6ybk1A/sddefault.jpg',
    'https://i.ytimg.com/vi/UohiD6ybk1A/hqdefault.jpg',
  ]);
});

test('videos.html is in every primary nav and home + videos pages have mount points', async () => {
  const indexHtml = await read('../index.html');
  const videosHtml = await read('../videos.html');
  assert.ok(indexHtml.includes('id="home-video"'));
  assert.ok(!videosHtml.includes('id="videos-hero"'), 'avoid duplicating the newest player above Part 1');
  assert.ok(videosHtml.includes('id="videos-series"'));

  for (const name of await readdir(new URL('../', import.meta.url))) {
    if (!name.endsWith('.html')) continue;
    const nav = (await read('../' + name)).match(/<nav id="primary-nav".*?<\/nav>/)?.[0];
    assert.ok(nav?.includes('href="videos.html"'), `${name} missing videos.html in primary nav`);
  }
});
