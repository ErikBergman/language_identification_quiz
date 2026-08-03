import { describe, expect, it } from 'vitest';

import { createAudioResponse, parseByteRange } from './audio-response';

describe('audio range responses', () => {
	it('parses bounded, open, and suffix byte ranges', () => {
		expect(parseByteRange('bytes=2-5', 10)).toEqual({ start: 2, end: 5 });
		expect(parseByteRange('bytes=7-', 10)).toEqual({ start: 7, end: 9 });
		expect(parseByteRange('bytes=-3', 10)).toEqual({ start: 7, end: 9 });
	});

	it('returns a partial response with cache diagnostics', async () => {
		const response = createAudioResponse(new Uint8Array([0, 1, 2, 3, 4]), 'bytes=1-3', 'hit');

		expect(response.status).toBe(206);
		expect(response.headers.get('content-range')).toBe('bytes 1-3/5');
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(response.headers.get('x-audio-cache')).toBe('hit');
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(new Uint8Array([1, 2, 3]));
	});

	it('rejects an invalid or unsatisfiable range', () => {
		const response = createAudioResponse(new Uint8Array(5), 'bytes=10-20', 'hit');

		expect(response.status).toBe(416);
		expect(response.headers.get('content-range')).toBe('bytes */5');
	});
});
