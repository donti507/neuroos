import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import test from 'node:test';
import {
  YOUTUBE_ID_RE,
  pickFirstLiveVideo,
  pickNewestLiveVideo,
  renderHomeFeaturedHtml,
  renderSeriesCardHtml,
  renderVideosHeroHtml,
  validateVideos,
} from '../js/videos-render.mjs';

const read = (rel) => readFile(new URL(rel, import.meta.url), 'utf8');

test('videos.json has valid 11-char YouTube IDs on live entries and no fake media on coming entries', async () => {
  const videos = validateVideos(JSON.parse(await read('../data/videos.json')));
  assert.equal(videos.length, 4);
  const live = videos.filter((v) => v.status === 'live');
  assert.ok(live.length >= 1);
  for (const v of live) {
    assert.match(v.youtube, YOUTUBE_ID_RE, `Invalid YouTube ID for video ${v.n}`);
  }
  for (const v of videos.filter((x) => x.status === 'coming')) {
    assert.equal(v.youtube, undefined, `Coming video ${v.n} must not have a YouTube ID`);
    assert.equal(v.length, undefined, `Coming video ${v.n} must not have a fake length`);
  }
});

test('every video card, home featured block, and hero player render cleanly', async () => {
  const videos = validateVideos(JSON.parse(await read('../data/videos.json')));
  const firstLive = pickFirstLiveVideo(videos);
  const homeHtml = renderHomeFeaturedHtml(firstLive);
  assert.ok(homeHtml.includes('Watch: What is NeuroOS? (2 min)'));
  assert.ok(homeHtml.includes(firstLive.summary));
  assert.ok(homeHtml.includes('href="videos.html"'));
  assert.ok(homeHtml.includes('See the full series'));
  assert.ok(homeHtml.includes(`https://i.ytimg.com/vi/${firstLive.youtube}/hqdefault.jpg`));
  assert.ok(!homeHtml.includes('youtube-nocookie.com'), 'iframe must only load on click');

  const heroHtml = renderVideosHeroHtml(pickNewestLiveVideo(videos));
  assert.ok(heroHtml.includes(firstLive.title));
  assert.ok(heroHtml.includes('data-play-video'));

  for (const v of videos) {
    const cardHtml = renderSeriesCardHtml(v);
    assert.ok(cardHtml.includes(`Part ${v.n}`), `Missing number for video ${v.n}`);
    assert.ok(cardHtml.includes(v.title), `Missing title for video ${v.n}`);
    assert.ok(cardHtml.includes(v.summary), `Missing summary for video ${v.n}`);
    if (v.status === 'live') {
      assert.ok(cardHtml.includes(`https://i.ytimg.com/vi/${v.youtube}/hqdefault.jpg`));
      assert.ok(cardHtml.includes(v.length));
    } else {
      assert.ok(cardHtml.includes('Coming soon'));
      assert.ok(!cardHtml.includes('i.ytimg.com'), 'Coming card must not show fake thumbnail');
    }
  }
});

test('pickNewestLiveVideo picks the latest live entry when multiple are live', () => {
  const sample = validateVideos([
    { n: 1, title: 'One', summary: 'S1', youtube: 'AAAAAAAAAAA', status: 'live' },
    { n: 2, title: 'Two', summary: 'S2', youtube: 'BBBBBBBBBBB', status: 'live' },
    { n: 3, title: 'Three', summary: 'S3', status: 'coming' },
  ]);
  assert.equal(pickNewestLiveVideo(sample)?.n, 2);
});

test('videos.html is in every primary nav and home + videos pages have mount points', async () => {
  const indexHtml = await read('../index.html');
  const videosHtml = await read('../videos.html');
  assert.ok(indexHtml.includes('id="home-video"'));
  assert.ok(videosHtml.includes('id="videos-hero"'));
  assert.ok(videosHtml.includes('id="videos-series"'));

  for (const name of await readdir(new URL('../', import.meta.url))) {
    if (!name.endsWith('.html')) continue;
    const nav = (await read('../' + name)).match(/<nav id="primary-nav".*?<\/nav>/)?.[0];
    assert.ok(nav?.includes('href="videos.html"'), `${name} missing videos.html in primary nav`);
  }
});
