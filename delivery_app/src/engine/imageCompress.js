// Resize a camera/gallery image to max 1280px on the long side, JPEG 0.82, returned as a data URL.
const MAX = 1280;
const QUALITY = 0.82;

export const compressImage = async (file) => {
	const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
	const scale = Math.min(1, MAX / Math.max(bitmap.width, bitmap.height));
	const canvas = document.createElement("canvas");
	canvas.width = Math.round(bitmap.width * scale);
	canvas.height = Math.round(bitmap.height * scale);
	canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
	bitmap.close?.();
	return canvas.toDataURL("image/jpeg", QUALITY);
};
