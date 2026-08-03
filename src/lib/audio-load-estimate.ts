export const AUDIO_LOAD_BENCHMARK = {
	concurrency: 6,
	firstBatchMs: 2_200,
	additionalBatchMs: 880,
	twentyClipMs: 4_840
} as const;

export function estimateAudioLoadMs(clipCount: number): number {
	if (!Number.isFinite(clipCount) || clipCount <= 0) return 0;

	const batches = Math.ceil(clipCount / AUDIO_LOAD_BENCHMARK.concurrency);
	return (
		AUDIO_LOAD_BENCHMARK.firstBatchMs +
		(batches - 1) * AUDIO_LOAD_BENCHMARK.additionalBatchMs
	);
}
