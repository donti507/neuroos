import './menu.mjs';
import {
  pickFirstLiveVideo,
  thumbnailUrls,
  renderHomeFeaturedHtml,
  renderSeriesCardHtml,
  validateVideos,
} from './videos-render.mjs';

function wireThumbnail(img, id) {
  const sources = thumbnailUrls(id);
  let index = 0;
  function check() {
    if (!img.complete) return;
    if (img.naturalWidth <= 120 && ++index < sources.length) {
      img.src = sources[index];
      return;
    }
    img.removeEventListener('load', check);
    img.removeEventListener('error', check);
    if (img.naturalWidth <= 120) img.remove();
  }
  img.addEventListener('load', check);
  img.addEventListener('error', check);
  check(); // The first request may already be cached.
}

function wireVideoFacades(root = document) {
  for (const player of root.querySelectorAll('.video-player[data-video-id]')) {
    const btn = player.querySelector('button[data-play-video]');
    if (!btn) continue;
    wireThumbnail(btn.querySelector('img'), player.dataset.videoId);
    btn.addEventListener('click', () => {
      const id = player.dataset.videoId || '';
      const title = player.dataset.videoTitle || 'NeuroOS video';
      const iframe = document.createElement('iframe');
      iframe.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}?autoplay=1&rel=0`;
      iframe.title = title;
      iframe.loading = 'lazy';
      iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
      iframe.allowFullscreen = true;
      iframe.referrerPolicy = 'strict-origin-when-cross-origin';
      player.replaceChildren(iframe);
      iframe.focus();
    });
  }
}

async function initVideos() {
  const homeBox = document.querySelector('#home-video');
  const seriesBox = document.querySelector('#videos-series');
  if (!homeBox && !seriesBox) return;

  const res = await fetch('data/videos.json');
  if (!res.ok) throw new Error(`Failed to load videos.json (${res.status})`);
  const videos = validateVideos(await res.json());

  if (homeBox) {
    const featured = pickFirstLiveVideo(videos);
    homeBox.innerHTML = renderHomeFeaturedHtml(featured);
    wireVideoFacades(homeBox);
  }
  if (seriesBox) {
    seriesBox.innerHTML = videos.map(renderSeriesCardHtml).join('');
    wireVideoFacades(seriesBox);
  }
}

initVideos().catch((err) => {
  console.error('Failed to initialize videos:', err);
});
