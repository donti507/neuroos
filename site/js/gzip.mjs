// Some hosts set Content-Encoding on .gz files, so fetch may already have inflated them.
export async function inflate(response) {
  if (!response.ok) throw Error('Anatomy download failed: '+response.status);
  const bytes = await response.arrayBuffer();
  if (new DataView(bytes).getUint16(0) !== 0x1f8b) return bytes;
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).arrayBuffer();
}
