// Live selfie camera for check-in in the HR app (/hrms, hr/shell.py).
//
// The HR app calls window.ik_selfie.open() from its check-in button: opens the front camera,
// waits for one face inside the oval, takes the photo itself, and sends it with the GPS position to
// inkasakti_theme.selfie.api. There is no way to pick a photo from the gallery.
//
// Face guidance adapted from employee_attendance_customization by suhana-3311 (MIT License,
// https://github.com/suhana-3311/employee_attendance_customization); MediaPipe Tasks Vision by Google (Apache-2.0).
// See NOTICE.md and LICENSE-MEDIAPIPE.txt.

const C = window.ik_selfie_core;
const T = C.TEXT;
const ASSET_BASE = "/assets/inkasakti_theme/vendor/mediapipe";
const START = "/api/method/inkasakti_theme.selfie.api.start";
const SUBMIT = "/api/method/inkasakti_theme.selfie.api.submit";

// capture tuning, same values as the source app
const REQUIRED_GOOD_FRAMES = 3;
const MAX_BAD_FRAMES = 2;
const WARMUP_MS = 300;
const MIN_FACE_HEIGHT = 0.2; // face may be small so the background shows where the photo was taken
const CIRCLE_RX = 0.24;
const CIRCLE_RY = 0.32;
const CIRCLE_TOLERANCE = 1.08;
const BURST_FRAMES = 3;
const SHARPNESS_GOOD = 55;
const SHARPNESS_MIN = 35;
const MAX_DRIFT = 10;
const SMALL_W = 64;
const SMALL_H = 48;
const MANUAL_AFTER_MS = 10000; // offer a shutter button if face guidance has not loaded by then

// ---------- face detector (loaded once, on first use, GPU then CPU) ----------
let detectorPromise = null;

function getDetector() {
	if (!detectorPromise) {
		detectorPromise = (async () => {
			const { FilesetResolver, FaceLandmarker } = await import(`${ASSET_BASE}/vision_bundle.esm.js`);
			const vision = await FilesetResolver.forVisionTasks(`${ASSET_BASE}/wasm`);
			const build = (delegate) =>
				FaceLandmarker.createFromOptions(vision, {
					baseOptions: { modelAssetPath: `${ASSET_BASE}/models/face_landmarker.task`, delegate },
					runningMode: "VIDEO",
					numFaces: 2,
					minFaceDetectionConfidence: 0.5,
					minFacePresenceConfidence: 0.5,
					minTrackingConfidence: 0.5,
				});
			try {
				return await build("GPU");
			} catch (e) {
				return build("CPU");
			}
		})().catch((error) => {
			detectorPromise = null;
			throw error;
		});
	}
	return detectorPromise;
}

// ---------- face checks (normalised 0..1 coordinates) ----------
function faceBox(points) {
	let left = 1, right = 0, top = 1, bottom = 0;
	for (const p of points) {
		left = Math.min(left, p.x); right = Math.max(right, p.x);
		top = Math.min(top, p.y); bottom = Math.max(bottom, p.y);
	}
	return { left, right, top, bottom };
}

function insideOval(box) {
	const rx = CIRCLE_RX * CIRCLE_TOLERANCE;
	const ry = CIRCLE_RY * CIRCLE_TOLERANCE;
	return [[box.left, box.top], [box.right, box.top], [box.left, box.bottom], [box.right, box.bottom]]
		.every(([x, y]) => ((x - 0.5) / rx) ** 2 + ((y - 0.5) / ry) ** 2 <= 1);
}

function eyesOpen(p) {
	const lw = Math.hypot(p[33].x - p[133].x, p[33].y - p[133].y);
	const lh = Math.hypot(p[159].x - p[145].x, p[159].y - p[145].y);
	const rw = Math.hypot(p[362].x - p[263].x, p[362].y - p[263].y);
	const rh = Math.hypot(p[386].x - p[374].x, p[386].y - p[374].y);
	return !!(lw && rw) && lh / lw > 0.1 && rh / rw > 0.1;
}

function facingCamera(p) {
	const l = p[33], r = p[263], nose = p[1];
	const width = Math.abs(r.x - l.x);
	if (!width) return false;
	const yaw = Math.abs(nose.x - (l.x + r.x) / 2) / width;
	const tilt = Math.abs(Math.atan2(r.y - l.y, r.x - l.x) * (180 / Math.PI));
	return yaw < 0.25 && tilt < 15;
}

function sharpness(ctx, w, h) {
	const px = ctx.getImageData(0, 0, w, h).data;
	const g = new Float32Array(w * h);
	for (let i = 0; i < w * h; i++) g[i] = 0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2];
	let sum = 0, sq = 0, n = 0;
	for (let y = 1; y < h - 1; y++) {
		for (let x = 1; x < w - 1; x++) {
			const i = y * w + x;
			const lap = 4 * g[i] - g[i - 1] - g[i + 1] - g[i - w] - g[i + w];
			sum += lap; sq += lap * lap; n++;
		}
	}
	if (!n) return 0;
	const mean = sum / n;
	return sq / n - mean * mean;
}

let smallCanvas = null;
function smallFrame(source) {
	smallCanvas = smallCanvas || Object.assign(document.createElement("canvas"), { width: SMALL_W, height: SMALL_H });
	const ctx = smallCanvas.getContext("2d", { willReadFrequently: true });
	ctx.drawImage(source, 0, 0, SMALL_W, SMALL_H);
	const d = ctx.getImageData(0, 0, SMALL_W, SMALL_H).data;
	const gray = new Uint8Array(SMALL_W * SMALL_H);
	for (let i = 0, p = 0; i < gray.length; i++, p += 4) gray[i] = (d[p] * 77 + d[p + 1] * 150 + d[p + 2] * 29) >> 8;
	return gray;
}
const drift = (a, b) => a.reduce((s, v, i) => s + Math.abs(v - b[i]), 0) / a.length;

// ---------- server ----------
async function post(url, body) {
	const response = await fetch(url, {
		method: "POST",
		credentials: "same-origin",
		headers: { "Content-Type": "application/json", Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
		body: JSON.stringify(body || {}),
	});
	const data = await response.json().catch(() => ({}));
	if (!response.ok) {
		const error = new Error(C.serverMessages(data).join(" ") || T.failed);
		error.server = true;
		throw error;
	}
	return data.message;
}

// ---------- screen ----------
let root = null;
let state = null;

function build() {
	root = document.createElement("div");
	root.className = "ik-cam";
	root.setAttribute("role", "dialog");
	root.setAttribute("aria-modal", "true");
	root.innerHTML = `
		<header><b class="ik-cam-title"></b><button type="button" class="ik-cam-close" aria-label="Tutup">&times;</button></header>
		<div class="ik-cam-body"><div class="ik-cam-stage">
			<video playsinline muted autoplay></video>
			<img class="ik-cam-preview" alt="Pratinjau swafoto" hidden>
			<span class="ik-cam-oval" aria-hidden="true"></span>
		</div></div>
		<p class="ik-cam-status" aria-live="polite"></p>
		<p class="ik-cam-meta"><span class="ik-cam-name"></span> <span class="ik-cam-gps"></span></p>
		<fieldset class="ik-cam-reason" hidden>
			<legend>${T.reasonTitle}</legend>
			<div class="ik-cam-reasons">${C.REASONS.map((r) => `<button type="button" aria-pressed="false" data-reason="${r}">${r}</button>`).join("")}</div>
			<textarea rows="2" maxlength="${C.NOTE_MAX}" placeholder="${T.notePlaceholder}" aria-label="Keterangan"></textarea>
		</fieldset>
		<fieldset class="ik-cam-reason ik-cam-late" hidden>
			<legend></legend>
			<div class="ik-cam-reasons">${C.LATE_CHECKOUT_REASONS.map((r) => `<button type="button" aria-pressed="false" data-late-reason="${r}">${r}</button>`).join("")}</div>
			<textarea rows="2" maxlength="${C.NOTE_MAX}" placeholder="${T.lateCheckoutPlaceholder}" aria-label="Keterangan telat check-out"></textarea>
		</fieldset>
		<div class="ik-cam-actions">
			<button type="button" class="ik-cam-shutter" hidden>Ambil foto</button>
			<button type="button" class="ik-cam-retake" hidden>Ulangi</button>
			<button type="button" class="ik-cam-send" hidden>Kirim</button>
		</div>`;
	root.querySelector(".ik-cam-close").addEventListener("click", close);
	root.querySelector(".ik-cam-retake").addEventListener("click", () => startCamera());
	root.querySelector(".ik-cam-send").addEventListener("click", send);
	root.querySelector(".ik-cam-shutter").addEventListener("click", () => capture(true));
	root.querySelectorAll("[data-reason]").forEach((b) =>
		b.addEventListener("click", () => {
			state.reason = b.dataset.reason;
			root.querySelectorAll("[data-reason]").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
			refreshSend();
		}),
	);
	root.querySelector(".ik-cam-reason:not(.ik-cam-late) textarea").addEventListener("input", (e) => {
		state.note = e.target.value;
		refreshSend();
	});
	root.querySelectorAll("[data-late-reason]").forEach((b) =>
		b.addEventListener("click", () => {
			state.lateReason = b.dataset.lateReason;
			root.querySelectorAll("[data-late-reason]").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
			refreshSend();
		}),
	);
	root.querySelector(".ik-cam-late textarea").addEventListener("input", (e) => {
		state.lateNote = e.target.value;
		refreshSend();
	});
	root.addEventListener("keydown", (e) => e.key === "Escape" && close());
	document.body.appendChild(root);
}

const $ = (sel) => root.querySelector(sel);
function status(text, tone) {
	const el = $(".ik-cam-status");
	el.textContent = text;
	el.dataset.tone = tone || "";
}
function mode(name) {
	root.dataset.mode = name; // camera | review | busy
	$("video").hidden = name !== "camera";
	$(".ik-cam-preview").hidden = name === "camera";
	$(".ik-cam-oval").hidden = name !== "camera";
	$(".ik-cam-retake").hidden = name === "camera";
	$(".ik-cam-send").hidden = name === "camera";
	$(".ik-cam-send").disabled = $(".ik-cam-retake").disabled = name === "busy";
	$(".ik-cam-shutter").hidden = !(name === "camera" && state && state.manual);
	refreshSend();
}

// Outside the office (or no GPS): the photo can only be sent with a reason and a note.
function currentZone() {
	const z = C.zone(state.office, state.lat, state.lng);
	return state.forceReason ? { ...z, inside: false } : z;
}
function refreshSend() {
	if (!root || !state) return;
	const reviewing = root.dataset.mode === "review";
	const waiting = state.office && !state.locDone; // GPS still searching
	const z = currentZone();
	const outsideOk = C.canSend({ ...z, reason: state.reason, note: state.note });
	const lateOk = C.canSendLateCheckout({ lateCheckout: state.lateCheckout, lateReason: state.lateReason, lateNote: state.lateNote });
	$(".ik-cam-reason:not(.ik-cam-late)").hidden = !(reviewing && !waiting && !z.inside);
	$(".ik-cam-late").hidden = !(reviewing && state.lateCheckout);
	$(".ik-cam-send").disabled = root.dataset.mode === "busy" || (reviewing && (waiting || !outsideOk || !lateOk));
}

function toast(text) {
	const el = Object.assign(document.createElement("div"), { className: "ik-toast", textContent: text });
	el.setAttribute("role", "status");
	document.body.appendChild(el);
	setTimeout(() => el.remove(), 3000);
}

function stopCamera() {
	if (!state) return;
	state.session++;
	cancelAnimationFrame(state.raf);
	clearTimeout(state.manualTimer);
	if (state.stream) state.stream.getTracks().forEach((t) => t.stop());
	state.stream = null;
	if (root) $("video").srcObject = null;
}

function close() {
	stopCamera();
	if (state && state.photoUrl) URL.revokeObjectURL(state.photoUrl);
	state = null;
	if (root) root.remove();
	root = null;
}

async function open(forceReason, breakEvent = null) {
	if (root) return;
	build();
	state = { session: 0, lat: null, lng: null, manual: false, office: null, locDone: false, reason: "", note: "", breakEvent, forceReason: !!forceReason, lateCheckout: false, shiftEnd: "16.30", lateReason: "", lateNote: "" };
	status(T.loading);
	$(".ik-cam-close").focus();
	try {
		const info = await post(START);
		if (!state) return;
		Object.assign(state, { token: info.token, action: info.next_action, office: info.office || null, lateCheckout: !breakEvent && !!info.late_checkout, shiftEnd: info.shift_end || "16.30" });
		$(".ik-cam-title").textContent = breakEvent || C.nextLabel(info.next_action);
		$(".ik-cam-name").textContent = info.employee_name || "";
		$(".ik-cam-late legend").textContent = T.lateCheckoutTitle.replace("{end}", state.shiftEnd);
	} catch (error) {
		status(error.server ? error.message : T.network, "err");
		return;
	}
	locate();
	startCamera();
}

function locate() {
	const gps = $(".ik-cam-gps");
	const done = () => {
		if (!state) return;
		state.locDone = true;
		gps.textContent = (state.office && C.locationText(currentZone())) || (state.lat == null ? T.noLocation : T.located);
		gps.dataset.tone = state.office && !currentZone().inside ? "warn" : "";
		refreshSend();
	};
	if (!navigator.geolocation) return done();
	gps.textContent = T.locating;
	navigator.geolocation.getCurrentPosition(
		(p) => {
			if (!state) return;
			state.lat = p.coords.latitude;
			state.lng = p.coords.longitude;
			done();
		},
		() => root && done(),
		{ enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
	);
}

async function startCamera() {
	stopCamera();
	if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
	Object.assign(state, { photo: null, photoUrl: "", good: 0, bad: 0, lock: null, lastTime: -1, capturing: false, detector: null });
	const session = ++state.session;
	mode("camera");
	status(T.loading);
	if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return status(C.messageFor({ name: "NotFoundError" }), "err");

	const detector = getDetector();
	detector.catch(() => {});
	state.manualTimer = setTimeout(() => {
		if (state && session === state.session && !state.detector) {
			state.manual = true;
			mode("camera");
			status(T.manual);
		}
	}, MANUAL_AFTER_MS);

	try {
		const stream = await navigator.mediaDevices.getUserMedia({
			audio: false,
			video: { facingMode: { ideal: "user" }, width: { ideal: 1280 }, height: { ideal: 960 } },
		});
		if (!state || session !== state.session) return stream.getTracks().forEach((t) => t.stop());
		state.stream = stream;
		const video = $("video");
		video.srcObject = stream;
		await video.play();
		if (video.videoWidth) $(".ik-cam-stage").style.aspectRatio = `${video.videoWidth} / ${video.videoHeight}`;
	} catch (error) {
		if (!state || session !== state.session) return;
		stopCamera();
		return status(C.messageFor(error), "err");
	}
	state.warmup = performance.now() + WARMUP_MS;
	status(T.noFace);
	try {
		state.detector = await detector;
	} catch (error) {
		// face guidance could not load (weak network): the camera stays on and the shutter button
		// appears after MANUAL_AFTER_MS, so the employee can still check in with a live photo
		return;
	}
	if (!state || session !== state.session) return;
	state.manual = false;
	mode("camera");
	loop();
}

let lastTimestamp = 0;
const nextTimestamp = () => (lastTimestamp = Math.max(performance.now(), lastTimestamp + 1));

function reject(text, reset) {
	state.bad++;
	if (reset || state.bad >= MAX_BAD_FRAMES) {
		state.good = 0;
		state.lock = null;
	}
	status(text);
}

function evaluate(video) {
	const small = smallFrame(video);
	const faces = state.detector.detectForVideo(video, nextTimestamp()).faceLandmarks || [];
	if (!faces.length) return reject(T.noFace);
	if (faces.length > 1) return reject(T.manyFaces);
	const points = faces[0];
	const box = faceBox(points);
	if (!insideOval(box)) return reject(T.outside);
	if (box.bottom - box.top < MIN_FACE_HEIGHT) return reject(T.closer);
	if (!eyesOpen(points)) return reject(T.eyes);
	if (!facingCamera(points)) return reject(T.straight);
	if (!state.good || !state.lock) state.lock = small;
	else if (drift(state.lock, small) > MAX_DRIFT) return reject(T.still, true);
	state.bad = 0;
	status(T.noFace);
	if (++state.good >= REQUIRED_GOOD_FRAMES) capture(false);
}

function loop() {
	if (!state || !state.detector || state.photo || state.capturing) return;
	const video = $("video");
	if (performance.now() >= state.warmup && video.readyState >= 2 && video.videoWidth && video.currentTime !== state.lastTime) {
		state.lastTime = video.currentTime;
		try {
			evaluate(video);
		} catch (e) {
			state.good = 0;
		}
		if (state.capturing) return;
	}
	state.raf = requestAnimationFrame(loop);
}

function grab(video) {
	const canvas = Object.assign(document.createElement("canvas"), { width: video.videoWidth, height: video.videoHeight });
	const ctx = canvas.getContext("2d", { willReadFrequently: true });
	ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
	return { canvas, sharpness: sharpness(ctx, canvas.width, canvas.height) };
}

async function capture(manual) {
	if (!state || !state.stream) return;
	state.capturing = true;
	status(T.capturing);
	const video = $("video");
	let best = null;
	for (let i = 0; i < BURST_FRAMES; i++) {
		const frame = grab(video);
		if (!best || frame.sharpness > best.sharpness) best = frame;
		if (best.sharpness >= SHARPNESS_GOOD) break;
		await new Promise((r) => setTimeout(r, 120));
	}
	if (!state || !state.stream) return;
	if (!manual && best.sharpness < SHARPNESS_MIN) {
		Object.assign(state, { capturing: false, good: 0, lock: null });
		status(T.blurry);
		return loop();
	}
	const blob = await new Promise((r) => best.canvas.toBlob(r, "image/jpeg", 0.85));
	if (!state || !blob) return;
	state.photo = blob;
	state.photoUrl = URL.createObjectURL(blob);
	$(".ik-cam-preview").src = state.photoUrl;
	stopCamera();
	mode("review");
	status(T.review, "ok");
	$(".ik-cam-send").focus();
}

const toBase64 = (blob) =>
	new Promise((resolve, reject) => {
		const reader = new FileReader();
		reader.onload = () => resolve(String(reader.result).split(",")[1]);
		reader.onerror = reject;
		reader.readAsDataURL(blob);
	});

async function send() {
	if (!state || !state.photo) return;
	mode("busy");
	status(T.sending);
	try {
		const image = await toBase64(state.photo);
		const inside = currentZone().inside;
		const result = await post(SUBMIT, {
			token: state.token,
			break_event: state.breakEvent,
			image,
			latitude: state.lat,
			longitude: state.lng,
			reason: inside ? null : state.reason,
			note: inside ? null : state.note,
			late_reason: state.lateCheckout ? state.lateReason : null,
			late_note: state.lateCheckout ? state.lateNote : null,
		});
		close();
		toast(result.break_event ? result.break_event + " \u00b7 " + result.status : C.successMessage(result.log_type, result.status));
		window.dispatchEvent(new CustomEvent("ik-selfie-done", { detail: result })); // HR v2 shows its success screen
	} catch (error) {
		// the token is single-use: start over so the next attempt gets a fresh one
		const message = error.server ? error.message : T.network;
		// the server measured the distance and found us outside: ask for the reason this time
		const outside = /di luar area kantor/i.test(message);
		const breakEvent = state && state.breakEvent;
		close();
		await open(outside, breakEvent);
		if (state) status(message, "err");
	}
}

window.addEventListener("pagehide", close);
window.ik_selfie = { open, close };
