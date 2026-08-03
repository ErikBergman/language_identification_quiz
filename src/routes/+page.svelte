<script lang="ts">
	import { onDestroy, onMount, tick } from 'svelte';

	import { getAudioEndpoint } from '$lib/audio-clips';
	import { estimateAudioLoadMs } from '$lib/audio-load-estimate';
	import { BUILD_ID } from '$lib/build';
	import { getPlayerView, type PlaybackPhase } from '$lib/player';
	import {
		advanceQuestion,
		createQuestions,
		getAnswerResult,
		type AnswerResult,
		type LanguageId
	} from '$lib/quiz';
	import type { PageData } from './$types';

	export let data: PageData;

	const AUDIO_START_TIMEOUT_MS = 20_000;
	const audioClips = data.audioManifest.clips;
	const languageOptions = data.audioManifest.languages.map((language) => ({
		id: language.id,
		label: language.name
	}));
	const questions = createQuestions(audioClips);
	const estimatedLoadMs = estimateAudioLoadMs(audioClips.length);
	const estimatedLoadSeconds = (estimatedLoadMs / 1_000).toFixed(1);
	type CachePhase = 'preparing' | 'ready' | 'partial';

	let audioElement: HTMLAudioElement;
	let phase: PlaybackPhase = 'loading';
	let audioSrc: string | null = null;
	let activeRequest: AbortController | null = null;
	let prepareRequest: AbortController | null = null;
	let progressTimer: number | undefined;
	let cachePhase: CachePhase = 'preparing';
	let cachedClipCount = 0;
	let loadProgress = 0;
	let questionIndex = 0;
	let selectedLanguageId: LanguageId | null = null;
	let answerResult: AnswerResult | null = null;
	let playButtonElement: HTMLButtonElement;
	let feedbackElement: HTMLParagraphElement;
	$: playerView = getPlayerView(phase);
	$: cacheMessage = getCacheMessage(cachePhase, cachedClipCount);
	$: currentQuestion = questions[questionIndex];
	$: isFinalQuestion = questionIndex === questions.length - 1;

	function getCacheMessage(currentPhase: CachePhase, cachedCount: number): string {
		switch (currentPhase) {
			case 'preparing':
				return `Preparing ${audioClips.length} clips · usually about ${estimatedLoadSeconds} seconds`;
			case 'ready':
				return `${audioClips.length} clips ready`;
			case 'partial':
				return `${cachedCount} of ${audioClips.length} clips ready; remaining clips load on demand`;
			default:
				return '';
		}
	}

	async function prepareAudio() {
		const request = new AbortController();
		prepareRequest = request;
		const startedAt = performance.now();

		progressTimer = window.setInterval(() => {
			const estimatedProgress = Math.floor(((performance.now() - startedAt) / estimatedLoadMs) * 100);
			loadProgress = Math.min(95, estimatedProgress);
		}, 50);

		const results = await Promise.allSettled(
			audioClips.map(async (clip) => {
				const response = await fetch(getAudioEndpoint(clip.id), { signal: request.signal });
				if (!response.ok) throw new Error(`Could not cache ${clip.id}.`);
				await response.arrayBuffer();
			})
		);

		if (request.signal.aborted) return;
		if (progressTimer !== undefined) window.clearInterval(progressTimer);
		progressTimer = undefined;
		prepareRequest = null;
		loadProgress = 100;
		cachedClipCount = results.filter((result) => result.status === 'fulfilled').length;
		cachePhase = cachedClipCount === audioClips.length ? 'ready' : 'partial';
		phase = 'ready';
	}

	function handlePlaying() {
		phase = 'playing';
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
						audioSrc = getAudioEndpoint(currentQuestion.clipId);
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

	async function submitAnswer(event: SubmitEvent) {
		event.preventDefault();
		if (!selectedLanguageId || answerResult) return;

		answerResult = getAnswerResult(currentQuestion, selectedLanguageId, languageOptions);
		await tick();
		feedbackElement.focus();
	}

	async function goToNextQuestion() {
		const nextState = advanceQuestion(
			{ questionIndex, selectedLanguageId, answerResult },
			questions.length
		);
		if (nextState.questionIndex === questionIndex) return;

		activeRequest?.abort();
		audioElement.pause();
		audioElement.removeAttribute('src');
		audioSrc = null;
		phase = 'ready';
		questionIndex = nextState.questionIndex;
		selectedLanguageId = nextState.selectedLanguageId;
		answerResult = nextState.answerResult;

		await tick();
		playButtonElement.focus();
	}

	onMount(() => void prepareAudio());
	onDestroy(() => {
		activeRequest?.abort();
		prepareRequest?.abort();
		if (progressTimer !== undefined) window.clearInterval(progressTimer);
	});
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
		<p class="intro">Listen to the clip, then identify the language.</p>
		<p class="question-count">Question {questionIndex + 1} of {questions.length}</p>

		<div class="player">
			<div class="load-meter" data-phase={cachePhase}>
				<progress
					aria-label="Preparing quiz audio"
					max="100"
					value={loadProgress}
				></progress>
				<p class="cache" data-cached-clips={cachedClipCount}>{cacheMessage}</p>
			</div>

			<audio
				bind:this={audioElement}
				preload="none"
				onplaying={handlePlaying}
				onwaiting={() => (phase = 'loading')}
				onended={() => (phase = 'ended')}
				onerror={() => phase !== 'timeout' && (phase = 'error')}
			></audio>

			<button
				bind:this={playButtonElement}
				type="button"
				onclick={playClip}
				disabled={playerView.disabled}
			>
				{playerView.buttonLabel}
			</button>
			<p
				class:error={phase === 'error' || phase === 'timeout'}
				role={phase === 'error' || phase === 'timeout' ? 'alert' : 'status'}
			>
				{playerView.statusMessage}
			</p>
		</div>

		<form class="question" onsubmit={submitAnswer}>
			<fieldset disabled={cachePhase === 'preparing' || answerResult !== null}>
				<legend>Which language is being spoken?</legend>
				<div class="options">
					{#each languageOptions as option}
						<label class:selected={selectedLanguageId === option.id}>
							<input
								type="radio"
								name="language-answer"
								value={option.id}
								bind:group={selectedLanguageId}
							/>
							<span>{option.label}</span>
						</label>
					{/each}
				</div>
			</fieldset>

			<button
				class="submit-answer"
				type="submit"
				disabled={cachePhase === 'preparing' || selectedLanguageId === null || answerResult !== null}
			>
				Check answer
			</button>

			{#if answerResult}
				<p
					bind:this={feedbackElement}
					class="feedback"
					class:correct={answerResult.wasCorrect}
					class:incorrect={!answerResult.wasCorrect}
					role="status"
					aria-live="polite"
					tabindex="-1"
				>
					{answerResult.message}
				</p>

				{#if isFinalQuestion}
					<p class="completion"><strong>Quiz complete.</strong> You answered all {questions.length} questions.</p>
				{:else}
					<button class="next-question" type="button" onclick={goToNextQuestion}>
						Next question
					</button>
				{/if}
			{/if}
		</form>

		<p class="source" data-clip-count={audioClips.length}>
			Source: <a href="https://huggingface.co/datasets/google/fleurs">FLEURS</a> via a
			<a href="https://huggingface.co/datasets/FluidInference/fleurs-full">file mirror</a>
			· revision <code>{data.audioManifest.sourceRelease.slice(0, 8)}</code> · CC BY 4.0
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

	.question-count {
		margin: -1rem 0 1rem;
		color: #35695a;
		font-size: 0.85rem;
		font-weight: 700;
	}

	.player {
		padding: 1.25rem;
		border: 1px solid #cfdbd3;
		border-radius: 0.75rem;
		background: #f7faf7;
	}

	.question {
		margin-top: 1rem;
		padding: 1.25rem;
		border: 1px solid #cfdbd3;
		border-radius: 0.75rem;
		background: #fff;
	}

	fieldset {
		min-width: 0;
		margin: 0 0 1rem;
		padding: 0;
		border: 0;
	}

	legend {
		margin-bottom: 0.75rem;
		font-size: 1.05rem;
		font-weight: 700;
	}

	.options {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 0.75rem;
	}

	.options label {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		padding: 0.8rem;
		border: 1px solid #b9c9c0;
		border-radius: 0.5rem;
		font-weight: 650;
		cursor: pointer;
	}

	.options label:hover,
	.options label.selected {
		border-color: #35695a;
		background: #edf5f0;
	}

	.options input {
		width: 1.1rem;
		height: 1.1rem;
		margin: 0;
		accent-color: #285c4d;
	}

	.options input:focus-visible {
		outline: 3px solid #9ac6b8;
		outline-offset: 3px;
	}

	.submit-answer {
		width: 100%;
	}

	.next-question {
		width: 100%;
		margin-top: 0.75rem;
	}

	.feedback {
		margin: 1rem 0 0;
		padding: 0.8rem;
		border-radius: 0.5rem;
		font-weight: 700;
	}

	.feedback.correct {
		border: 1px solid #77a58f;
		background: #e8f4ed;
		color: #234e42;
	}

	.feedback.incorrect {
		border: 1px solid #d9a6a6;
		background: #fff0f0;
		color: #842727;
	}

	.feedback:focus {
		outline: 3px solid #9ac6b8;
		outline-offset: 3px;
	}

	.completion {
		margin: 1rem 0 0;
		padding: 0.8rem;
		border: 1px solid #77a58f;
		border-radius: 0.5rem;
		background: #e8f4ed;
		color: #234e42;
	}

	.load-meter {
		margin-bottom: 1rem;
	}

	progress {
		display: block;
		width: 100%;
		height: 0.45rem;
		overflow: hidden;
		border: 0;
		border-radius: 999px;
		background: #dce7e0;
		accent-color: #35695a;
	}

	progress::-webkit-progress-bar {
		background: #dce7e0;
	}

	progress::-webkit-progress-value {
		background: #35695a;
		transition: width 120ms linear;
	}

	progress::-moz-progress-bar {
		background: #35695a;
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

	.player .load-meter p.cache {
		margin-top: 0.45rem;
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

	@media (max-width: 30rem) {
		.options {
			grid-template-columns: 1fr;
		}
	}
</style>
