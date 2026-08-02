import type { AudioCacheStatus } from './audio-cache';

type ByteRange = {
	start: number;
	end: number;
};

export function parseByteRange(rangeHeader: string, byteLength: number): ByteRange | null {
	const match = /^bytes=(\d*)-(\d*)$/.exec(rangeHeader);
	if (!match || (!match[1] && !match[2])) return null;

	let start: number;
	let end: number;

	if (!match[1]) {
		const suffixLength = Number(match[2]);
		if (!Number.isInteger(suffixLength) || suffixLength <= 0) return null;
		start = Math.max(0, byteLength - suffixLength);
		end = byteLength - 1;
	} else {
		start = Number(match[1]);
		end = match[2] ? Number(match[2]) : byteLength - 1;
	}

	if (
		!Number.isInteger(start) ||
		!Number.isInteger(end) ||
		start < 0 ||
		end < start ||
		start >= byteLength
	) {
		return null;
	}

	return { start, end: Math.min(end, byteLength - 1) };
}

export function createAudioResponse(
	bytes: Uint8Array,
	rangeHeader: string | null,
	cacheStatus: AudioCacheStatus
): Response {
	const headers = new Headers({
		'accept-ranges': 'bytes',
		'cache-control': 'private, max-age=3600',
		'content-type': 'audio/wav',
		'x-audio-cache': cacheStatus
	});

	if (!rangeHeader) {
		headers.set('content-length', String(bytes.byteLength));
		return new Response(new Uint8Array(bytes), { status: 200, headers });
	}

	const range = parseByteRange(rangeHeader, bytes.byteLength);
	if (!range) {
		headers.set('content-range', `bytes */${bytes.byteLength}`);
		return new Response(null, { status: 416, headers });
	}

	const body = bytes.slice(range.start, range.end + 1);
	headers.set('content-length', String(body.byteLength));
	headers.set('content-range', `bytes ${range.start}-${range.end}/${bytes.byteLength}`);

	return new Response(new Uint8Array(body), { status: 206, headers });
}
