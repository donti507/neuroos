export const YOUTUBE_ID_RE = /^[A-Za-z0-9_-]{11}$/;

export function escapeHtml(text) {
  return String(text ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function validateVideos(videos) {
  if (!Array.isArray(videos) || videos.length === 0) {
    throw new Error('videos.json must be a non-empty array');
  }
  for (const entry of videos) {
    if (!Number.isInteger(entry?.n) || entry.n < 1) {
      throw new Error(`Invalid video number: ${entry?.n}`);
    }
    if (typeof entry?.title !== 'string' || !entry.title.trim()) {
      throw new Error(`Video ${entry?.n} missing title`);
    }
    if (typeof entry?.summary !== 'string' || !entry.summary.trim()) {
      throw new Error(`Video ${entry?.n} missing summary`);
    }
    if (entry.status !== 'live' && entry.status !== 'coming') {
      throw new Error(`Video ${entry.n} has invalid status: ${entry.status}`);
    }
    if (entry.status === 'live') {
      if (typeof entry.youtube !== 'string' || !YOUTUBE_ID_RE.test(entry.youtube)) {
        throw new Error(`Live video ${entry.n} has invalid 11-character YouTube ID: ${entry.youtube}`);
      }
    }
  }
  return videos;
}

export function pickNewestLiveVideo(videos) {
  const live = videos.filter((v) => v.status === 'live');
  return live.length ? live[live.length - 1] : null;
}

export function pickFirstLiveVideo(videos) {
  return videos.find((v) => v.status === 'live') || null;
}

export function renderVideoFacadeHtml(video) {
  const id = escapeHtml(video.youtube);
  const title = escapeHtml(video.title);
  return (
    `<div class="video-player" data-video-id="${id}" data-video-title="${title}">` +
      `<button type="button" class="video-facade" data-play-video aria-label="Play ${title}" title="Play ${title}">` +
        `<img src="https://i.ytimg.com/vi/${id}/hqdefault.jpg" alt="${title}" loading="lazy" decoding="async">` +
        `<span class="video-play-btn" aria-hidden="true">` +
          `<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>` +
        `</span>` +
      `</button>` +
    `</div>`
  );
}

export function renderHomeFeaturedHtml(video) {
  if (!video) return '';
  const heading = `Watch: ${video.title}${video.length ? ` (${video.length})` : ''}`;
  return (
    `${renderVideoFacadeHtml(video)}` +
    `<div class="video-featured-copy">` +
      `<p class="eyebrow">Video series · Part ${escapeHtml(video.n)}</p>` +
      `<h2>${escapeHtml(heading)}</h2>` +
      `<p>${escapeHtml(video.summary)}</p>` +
      `<a class="button primary" href="videos.html">See the full series</a>` +
    `</div>`
  );
}

export function renderVideosHeroHtml(video) {
  if (!video) {
    return `<p class="eyebrow">Video series</p><p>No live videos published yet.</p>`;
  }
  const lengthHtml = video.length ? `<span class="video-length">${escapeHtml(video.length)}</span>` : '';
  return (
    `<div class="video-hero-block">` +
      `<div class="video-hero-meta">` +
        `<div>` +
          `<p class="eyebrow">Latest · Part ${escapeHtml(video.n)}</p>` +
          `<h2>${escapeHtml(video.title)}</h2>` +
        `</div>` +
        lengthHtml +
      `</div>` +
      `<p>${escapeHtml(video.summary)}</p>` +
      `${renderVideoFacadeHtml(video)}` +
    `</div>`
  );
}

export function renderSeriesCardHtml(video) {
  const isLive = video.status === 'live';
  const metaRight = isLive
    ? (video.length ? `<span class="video-length">${escapeHtml(video.length)}</span>` : '')
    : `<span class="badge badge-coming">Coming soon</span>`;
  const mediaHtml = isLive ? renderVideoFacadeHtml(video) : '';
  return (
    `<article class="card video-card" data-video-n="${escapeHtml(video.n)}" data-video-status="${escapeHtml(video.status)}">` +
      `<div class="video-card-head">` +
        `<span class="video-num">Part ${escapeHtml(video.n)}</span>` +
        `${metaRight}` +
      `</div>` +
      `<h3>${escapeHtml(video.title)}</h3>` +
      `<p>${escapeHtml(video.summary)}</p>` +
      `${mediaHtml}` +
    `</article>`
  );
}
