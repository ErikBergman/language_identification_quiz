<script lang="ts">
	import { onDestroy } from 'svelte';

	import { AUDIO_CLIPS, FLEURS_MIRROR_REVISION, getAudioEndpoint } from '$lib/audio-clips';
	import { BUILD_ID } from '$lib/build';
	import { getPlayerView, type PlaybackPhase } from '$lib/player';

	const AUDIO_START_TIMEOUT_MS = 20_000;
	const primaryClip = AUDIO_CLIPS[0];
	const remainingClips = AUDIO_CLIPS.slice(1);
	type CachePhase = 'idle' | 'prefetching' | 'ready' | 'partial';

	let audioElement: HTMLAudioElement;
	let phase: PlaybackPhase = 'ready';
	let audioSrc: string | null = null;
	let activeRequest: AbortController | null = null;
	let cachePhase: CachePhase = 'idle';
	let cachedClipCount = 0;
	let prefetchStarted = false;
	$: playerView = getPlayerView(phase);
	$: cacheMessage = getCacheMessage(cachePhase, cachedClipCount);

	function getCacheMessage(currentPhase: CachePhase, cachedCount: number): string {
		switch (currentPhase) {
			case 'prefetching':
				return `Local cache: ${cachedCount} of ${AUDIO_CLIPS.length} clips ready; fetching the rest…`;
			case 'ready':
				return `Local cache: all ${AUDIO_CLIPS.length} clips ready.`;
			case 'partial':
				return `Local cache: ${cachedCount} of ${AUDIO_CLIPS.length} clips ready.`;
			case 'idle':
			default:
				return `Local cache: the first clip loads on demand; ${remainingClips.length} more prefetch after playback starts.`;
		}
	}

	async function prefetchRemainingClips() {
		if (prefetchStarted) return;
		prefetchStarted = true;
		cachedClipCount = 1;
		cachePhase = 'prefetching';

		const results = await Promise.allSettled(
			remainingClips.map(async (clip) => {
				const response = await fetch(getAudioEndpoint(clip.id));
				if (!response.ok) throw new Error(`Could not cache ${clip.id}.`);
				await response.arrayBuffer();
			})
		);

		cachedClipCount = 1 + results.filter((result) => result.status === 'fulfilled').length;
		cachePhase = cachedClipCount === AUDIO_CLIPS.length ? 'ready' : 'partial';
	}

	function handlePlaying() {
		phase = 'playing';
		void prefetchRemainingClips();
	}

	async function playClip() {
		phase = 'loading';
		let timedOut = false;
		const request = new AbortController();
		activeRequest = request;
		let timeoutId: number | undefined;
		const timeout = new Promise<never>((_, reject) => {
			timeoutId = window.setTimeout(() => {
				timedOut = true;
				request.abort();
				reject(new Error('Remote audio startup timed out.'));
			}, AUDIO_START_TIMEOUT_MS);
		});

		if (audioElement.ended) {
			audioElement.currentTime = 0;
		}

		try {
			await Promise.race([
				(async () => {
					if (!audioSrc) {
						audioSrc = getAudioEndpoint(primaryClip.id);
						audioElement.src = audioSrc;
						audioElement.load();
					}

					await audioElement.play();
				})(),
				timeout
			]);
		} catch {
			audioSrc = null;
			audioElement.pause();
			audioElement.removeAttribute('src');
			phase = timedOut ? 'timeout' : 'error';
		} finally {
			if (timeoutId !== undefined) window.clearTimeout(timeoutId);
			if (activeRequest === request) activeRequest = null;
		}
	}

	onDestroy(() => activeRequest?.abort());
</script>

<svelte:head>
	<title>Language Identification Quiz</title>
	<meta
		name="description"
		content="A local quiz for learning to identify spoken languages."
	/>
</svelte:head>

<main>
	<section aria-labelledby="project-title">
		<p class="eyebrow">Listening practice</p>
		<h1 id="project-title">Language Identification Quiz</h1>
			<p class="intro">Play one pinned FLEURS clip while two more enter a verified local cache.</p>

		<div class="player">
			<audio
				bind:this={audioElement}
				preload="none"
				onplaying={handlePlaying}
				onwaiting={() => (phase = 'loading')}
				onended={() => (phase = 'ended')}
				onerror={() => phase !== 'timeout' && (phase = 'error')}
			></audio>

			<button type="button" onclick={playClip} disabled={playerView.disabled}>
				{playerView.buttonLabel}
			</button>
			<p
				class:error={phase === 'error' || phase === 'timeout'}
				role={phase === 'error' || phase === 'timeout' ? 'alert' : 'status'}
			>
				{playerView.statusMessage}
			</p>
			<p class="cache" data-cached-clips={cachedClipCount}>{cacheMessage}</p>
		</div>

		<p class="source" data-clip-count={AUDIO_CLIPS.length}>
			Source: <a href="https://huggingface.co/datasets/google/fleurs">FLEURS</a> via a
			<a href="https://huggingface.co/datasets/FluidInference/fleurs-full">file mirror</a>
			· revision <code>{FLEURS_MIRROR_REVISION.slice(0, 8)}</code> · CC BY 4.0
		</p>
		<p class="build">Build <code>{BUILD_ID}</code></p>
	</section>
</main>

<style>
	:global(*) {
		box-sizing: border-box;
	}

	:global(body) {
		margin: 0;
		font-family:
			Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
		color: #172321;
		background: #f1f4ef;
	}

	main {
		display: grid;
		min-height: 100vh;
		place-items: center;
		padding: 2rem;
	}

	section {
		width: min(100%, 42rem);
		padding: clamp(2rem, 8vw, 5rem);
		border: 1px solid #cfdbd3;
		border-radius: 1rem;
		background: #fff;
		box-shadow: 0 1.5rem 4rem rgb(27 64 53 / 10%);
	}

	.eyebrow {
		margin: 0 0 0.75rem;
		color: #35695a;
		font-size: 0.75rem;
		font-weight: 700;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}

	h1 {
		margin: 0;
		font-size: clamp(2.25rem, 8vw, 4rem);
		font-weight: 650;
		letter-spacing: -0.04em;
		line-height: 1;
	}

	.intro {
		margin: 1.5rem 0 2rem;
		color: #52615d;
		font-size: 1.125rem;
	}

	.player {
		padding: 1.25rem;
		border: 1px solid #cfdbd3;
		border-radius: 0.75rem;
		background: #f7faf7;
	}

	button {
		min-width: 8.5rem;
		padding: 0.75rem 1.1rem;
		border: 0;
		border-radius: 0.5rem;
		color: #fff;
		background: #285c4d;
		font: inherit;
		font-weight: 700;
		cursor: pointer;
	}

	button:hover:not(:disabled) {
		background: #1f493e;
	}

	button:focus-visible {
		outline: 3px solid #9ac6b8;
		outline-offset: 3px;
	}

	button:disabled {
		cursor: wait;
		opacity: 0.65;
	}

	.player p {
		margin: 0.75rem 0 0;
		color: #52615d;
		font-size: 0.9rem;
	}

	.player p.error {
		color: #9b2c2c;
	}

	.player p.cache {
		color: #35695a;
		font-size: 0.8rem;
	}

	.source {
		margin: 1rem 0 2rem;
		color: #65716e;
		font-size: 0.8rem;
	}

	a {
		color: #285c4d;
	}

	a:hover {
		text-decoration-thickness: 2px;
	}

	.build {
		margin: 0;
		color: #65716e;
		font-size: 0.875rem;
	}

	code {
		padding: 0.2rem 0.45rem;
		border-radius: 0.3rem;
		background: #e6eee9;
		color: #234e42;
		font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
	}
</style>
