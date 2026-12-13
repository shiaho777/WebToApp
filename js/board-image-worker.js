self.onmessage = async ({ data: file }) => {
  let bitmap;
  try {
    bitmap = await createImageBitmap(file);
    const ratio = Math.min(1, 2048 / Math.max(bitmap.width, bitmap.height));
    const canvas = new OffscreenCanvas(Math.max(1, Math.round(bitmap.width * ratio)), Math.max(1, Math.round(bitmap.height * ratio)));
    canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await canvas.convertToBlob({ type: 'image/webp', quality: 0.88 });
    const scale = 128 / Math.max(canvas.width, canvas.height);
    const thumb = new OffscreenCanvas(Math.max(1, Math.round(canvas.width * scale)), Math.max(1, Math.round(canvas.height * scale)));
    thumb.getContext('2d').drawImage(canvas, 0, 0, thumb.width, thumb.height);
    const preview = await thumb.convertToBlob();
    self.postMessage({ preview, blob: blob.type === 'image/webp' && blob.size < file.size ? blob : file });
  } catch {
    self.postMessage({ blob: file });
  } finally {
    bitmap?.close();
  }
};
