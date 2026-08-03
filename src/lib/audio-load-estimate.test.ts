import { describe, expect, it } from 'vitest';

import { AUDIO_LOAD_BENCHMARK, estimateAudioLoadMs } from './audio-load-estimate';

describe('audio loading estimate', () => {
	it('uses one measured cold-load window for up to six concurrent clips', () => {
		expect(estimateAudioLoadMs(1)).toBe(2_200);
		expect(estimateAudioLoadMs(3)).toBe(2_200);
		expect(estimateAudioLoadMs(4)).toBe(2_200);
		expect(estimateAudioLoadMs(6)).toBe(2_200);
	});

	it('matches the measured twenty-clip six-way benchmark', () => {
		expect(estimateAudioLoadMs(20)).toBe(AUDIO_LOAD_BENCHMARK.twentyClipMs);
	});

	it('handles an empty or invalid manifest', () => {
		expect(estimateAudioLoadMs(0)).toBe(0);
		expect(estimateAudioLoadMs(Number.NaN)).toBe(0);
	});
});
