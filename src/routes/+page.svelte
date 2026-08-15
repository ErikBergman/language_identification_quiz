<script lang="ts">
	import { onDestroy, onMount, tick } from 'svelte';

	import { getAudioEndpoint } from '$lib/audio-clips';
	import { estimateAudioLoadMs } from '$lib/audio-load-estimate';
	import { createAttemptEvent, type AttemptEvent } from '$lib/attempts';
	import {
		AUDIO_REPORT_CATEGORIES,
		createAudioReport,
		getNextUnquarantinedQuestionIndex,
		type AudioReport,
		type AudioReportCategory
	} from '$lib/audio-reports';
	import { BUILD_ID } from '$lib/build';
	import { buildDevAnswerPlan, type DevAnswerMode } from '$lib/dev-actions';
	import { summarizePerformance } from '$lib/performance-summary';
	import { getPlayerView, type PlaybackPhase } from '$lib/player';
	import {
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
	const initialAudioReports = data.audioReports;
	const initialQuestionIndex = getNextUnquarantinedQuestionIndex(questions, -1, initialAudioReports);
	const devPanelEnabled = import.meta.env.DEV;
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
	let questionIndex = initialQuestionIndex ?? 0;
	let selectedLanguageId: LanguageId | null = null;
	let answerResult: AnswerResult | null = null;
	let attemptEvents: AttemptEvent[] = data.attemptEvents;
	let pendingAttemptEvent: AttemptEvent | null = null;
	let answerSubmissionPending = false;
	let questionStartedAt = 0;
	let playCount = 0;
	let audioReports: AudioReport[] = initialAudioReports;
	let pendingAudioReport: AudioReport | null = null;
	let reportSubmissionPending = false;
	let persistenceError = '';
	let reportPanelOpen = false;
	let reportCategory: AudioReportCategory | '' = '';
	let reportNote = '';
	let reportConfirmation = '';
	let quizCompletedByReport = initialQuestionIndex === null;
	let devActionPending: DevAnswerMode | null = null;
	let devActionMessage = '';
	let playButtonElement: HTMLButtonElement;
	let feedbackElement: HTMLParagraphElement;
	let reportConfirmationElement: HTMLParagraphElement;
	$: playerView = getPlayerView(phase);
	$: cacheMessage = getCacheMessage(cachePhase, cachedClipCount);
	$: currentQuestion = questions[questionIndex];
	$: nextQuestionIndex = getNextUnquarantinedQuestionIndex(questions, questionIndex, audioReports);
	$: isFinalQuestion = nextQuestionIndex === null;
	$: availableQuestionCount =
		questions.length - new Set(audioReports.map((report) => report.clipId)).size;
	$: performanceSummary = summarizePerformance(attemptEvents, languageOptions);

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
		questionStartedAt = performance.now();
	}

	function handlePlaying() {
		phase = 'playing';
	}

	async function persistRecord(endpoint: string, record: AttemptEvent | AudioReport): Promise<void> {
		const response = await fetch(endpoint, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify(record)
		});
		if (!response.ok) throw new Error(`Persistence request failed with ${response.status}.`);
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
					playCount += 1;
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
		if (!selectedLanguageId || answerResult || answerSubmissionPending) return;

		const submittedLanguageId = selectedLanguageId;
		pendingAttemptEvent ??= createAttemptEvent({
			id: `attempt-${crypto.randomUUID()}`,
			occurredAt: new Date(),
			question: currentQuestion,
			selectedLanguageId: submittedLanguageId,
			responseTimeMs: Math.max(0, Math.round(performance.now() - questionStartedAt)),
			replayCount: Math.max(0, playCount - 1)
		});
		answerSubmissionPending = true;
		persistenceError = '';

		try {
			await persistRecord('/api/attempts', pendingAttemptEvent);
			if (!attemptEvents.some((attempt) => attempt.id === pendingAttemptEvent?.id)) {
				attemptEvents = [...attemptEvents, pendingAttemptEvent];
			}
			pendingAttemptEvent = null;
			answerResult = getAnswerResult(currentQuestion, submittedLanguageId, languageOptions);
			await tick();
			feedbackElement.focus();
		} catch {
			persistenceError = 'The answer could not be saved. Check the local server and try again.';
		} finally {
			answerSubmissionPending = false;
		}
	}

	async function goToNextQuestion() {
		if (!answerResult || nextQuestionIndex === null) return;

		resetPlayer();
		questionIndex = nextQuestionIndex;
		selectedLanguageId = null;
		answerResult = null;
		playCount = 0;
		questionStartedAt = performance.now();

		await tick();
		playButtonElement.focus();
	}

	function resetPlayer() {
		activeRequest?.abort();
		if (audioElement) {
			audioElement.pause();
			audioElement.removeAttribute('src');
		}
		audioSrc = null;
		phase = 'ready';
	}

	async function runDevAutofill(mode: DevAnswerMode) {
		if (devActionPending) return;

		const quarantinedClipIds = new Set(audioReports.map((report) => report.clipId));
		const availableQuestions = questions.filter(
			(question) => !quarantinedClipIds.has(question.clipId)
		);
		if (availableQuestions.length === 0) {
			devActionMessage = 'No unquarantined questions are available.';
			return;
		}

		const plan = buildDevAnswerPlan(
			availableQuestions,
			languageOptions.map((option) => option.id),
			mode
		);
		const startedAt = Date.now();
		const generatedAttempts = plan.map(({ question, selectedLanguageId }, index) =>
			createAttemptEvent({
				id: `dev-attempt-${crypto.randomUUID()}`,
				occurredAt: new Date(startedAt + index),
				question,
				selectedLanguageId,
				responseTimeMs: 0,
				replayCount: 0
			})
		);

		devActionPending = mode;
		devActionMessage = '';
		persistenceError = '';
		const persistedAttempts: AttemptEvent[] = [];
		try {
			for (const attempt of generatedAttempts) {
				await persistRecord('/api/attempts', attempt);
				persistedAttempts.push(attempt);
			}
		} catch {
			persistenceError = `The developer action saved ${persistedAttempts.length} of ${generatedAttempts.length} answers before failing.`;
		} finally {
			attemptEvents = [...attemptEvents, ...persistedAttempts];
			devActionPending = null;
		}

		if (persistedAttempts.length !== generatedAttempts.length) return;

		const finalAnswer = plan[plan.length - 1];
		const finalQuestionIndex = questions.findIndex(
			(question) => question.id === finalAnswer.question.id
		);
		resetPlayer();
		quizCompletedByReport = false;
		questionIndex = finalQuestionIndex;
		selectedLanguageId = finalAnswer.selectedLanguageId;
		answerResult = getAnswerResult(
			finalAnswer.question,
			finalAnswer.selectedLanguageId,
			languageOptions
		);
		const correctCount = generatedAttempts.filter((attempt) => attempt.wasCorrect).length;
		devActionMessage = `Added ${generatedAttempts.length} ${mode} developer answers · ${correctCount} correct.`;
	}

	async function submitAudioReport(event: SubmitEvent) {
		event.preventDefault();
		if (!reportCategory || answerResult || quizCompletedByReport || reportSubmissionPending) return;

		pendingAudioReport ??= createAudioReport(currentQuestion.clipId, reportCategory, reportNote);
		reportSubmissionPending = true;
		persistenceError = '';

		try {
			await persistRecord('/api/audio-reports', pendingAudioReport);
		} catch {
			persistenceError = 'The audio report could not be saved. Check the local server and try again.';
			reportSubmissionPending = false;
			return;
		}

		const report = pendingAudioReport;
		pendingAudioReport = null;
		reportSubmissionPending = false;
		audioReports = [...audioReports, report];
		reportConfirmation = 'Report saved locally. This clip remains quarantined after restart.';
		const nextQuestionIndex = getNextUnquarantinedQuestionIndex(
			questions,
			questionIndex,
			audioReports
		);

		resetPlayer();
		selectedLanguageId = null;
		answerResult = null;
		playCount = 0;
		reportPanelOpen = false;
		reportCategory = '';
		reportNote = '';

		if (nextQuestionIndex === null) {
			quizCompletedByReport = true;
		} else {
			questionIndex = nextQuestionIndex;
			questionStartedAt = performance.now();
		}

		await tick();
		reportConfirmationElement.focus();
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
		<p class="question-count">
			{quizCompletedByReport ? 'Quiz complete' : `Question ${questionIndex + 1} of ${questions.length}`}
		</p>

		{#if reportConfirmation}
			<p
				bind:this={reportConfirmationElement}
				class="report-confirmation"
				role="status"
				aria-live="polite"
				tabindex="-1"
			>
				{reportConfirmation}
			</p>
		{/if}

		{#if persistenceError}
			<p class="persistence-error" role="alert">{persistenceError}</p>
		{/if}

		{#if devPanelEnabled}
			<details class="dev-panel">
				<summary>Developer tools</summary>
				<p>Quick actions for exercising quiz data and flows.</p>
				<div class="dev-actions">
					<button
						type="button"
						onclick={() => runDevAutofill('correct')}
						disabled={devActionPending !== null}
					>
						{devActionPending === 'correct' ? 'Answering…' : 'Answer all correctly'}
					</button>
					<button
						type="button"
						onclick={() => runDevAutofill('random')}
						disabled={devActionPending !== null}
					>
						{devActionPending === 'random' ? 'Answering…' : 'Answer all randomly'}
					</button>
				</div>
				{#if devActionMessage}
					<p class="dev-status" role="status" aria-live="polite">{devActionMessage}</p>
				{/if}
			</details>
		{/if}

		<div class="performance-summary" aria-labelledby="performance-title">
			<h2 id="performance-title">Performance</h2>
			{#if performanceSummary.attemptCount === 0}
				<p class="performance-empty">Answer a question to see your accuracy here.</p>
			{:else}
				<p class="overall-accuracy">
					<strong>{performanceSummary.accuracyPercent}% overall</strong>
					· {performanceSummary.correctCount} of {performanceSummary.attemptCount} answers correct
				</p>
				<div class="performance-table-wrap">
					<table>
						<caption>Accuracy by tested language</caption>
						<thead>
							<tr>
								<th scope="col">Language</th>
								<th scope="col">Correct</th>
								<th scope="col">Attempts</th>
								<th scope="col">Accuracy</th>
							</tr>
						</thead>
						<tbody>
							{#each performanceSummary.languages as language}
								<tr>
									<th scope="row">{language.label}</th>
									<td>{language.correctCount}</td>
									<td>{language.attemptCount}</td>
									<td>
										{language.accuracyPercent === null
											? 'No attempts'
											: `${language.accuracyPercent}%`}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		</div>

		{#if quizCompletedByReport}
			<p class="completion">
				<strong>Quiz complete.</strong> You reached the end with {audioReports.length}
				reported {audioReports.length === 1 ? 'clip' : 'clips'} skipped without scoring.
			</p>
		{:else}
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
				disabled={cachePhase === 'preparing' || selectedLanguageId === null || answerResult !== null || answerSubmissionPending}
			>
				{answerSubmissionPending ? 'Saving…' : 'Check answer'}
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
					<p class="completion"><strong>Quiz complete.</strong> You answered all {availableQuestionCount} available questions.</p>
				{:else}
					<button class="next-question" type="button" onclick={goToNextQuestion}>
						Next question
					</button>
				{/if}
			{/if}
		</form>

		{#if answerResult === null}
			<div class="report-audio">
				<button
					class="report-toggle"
					type="button"
					onclick={() => (reportPanelOpen = !reportPanelOpen)}
					aria-expanded={reportPanelOpen}
					aria-controls="audio-report-form"
				>
					Report audio problem
				</button>

				{#if reportPanelOpen}
					<form id="audio-report-form" class="report-form" onsubmit={submitAudioReport}>
						<label for="report-category">What is wrong with this clip?</label>
						<select id="report-category" bind:value={reportCategory} required>
							<option value="" disabled>Select a category</option>
							{#each AUDIO_REPORT_CATEGORIES as category}
								<option value={category.id}>{category.label}</option>
							{/each}
						</select>

						<label for="report-note">Note <span>(optional)</span></label>
						<textarea
							id="report-note"
							bind:value={reportNote}
							rows="3"
							maxlength="500"
						></textarea>

						<div class="report-actions">
							<button type="submit" disabled={!reportCategory || reportSubmissionPending}>
								{reportSubmissionPending ? 'Saving…' : 'Report and skip'}
							</button>
							<button class="cancel-report" type="button" onclick={() => (reportPanelOpen = false)}>
								Cancel
							</button>
						</div>
					</form>
				{/if}
			</div>
		{/if}

		<details class="attempt-events">
			<summary>Stored attempt events ({attemptEvents.length})</summary>
			{#if attemptEvents.length === 0}
				<p>No submitted answers have been stored.</p>
			{:else}
				<ol>
					{#each attemptEvents as attempt}
						<li>
							<p><strong>{attempt.id}</strong> · {attempt.wasCorrect ? 'correct' : 'incorrect'}</p>
							<dl>
								<div><dt>Occurred</dt><dd>{attempt.occurredAt}</dd></div>
								<div><dt>Question</dt><dd><code>{attempt.questionId}</code></dd></div>
								<div><dt>Clip</dt><dd><code>{attempt.clipId}</code></dd></div>
								<div><dt>Correct language</dt><dd><code>{attempt.correctLanguageId}</code></dd></div>
								<div><dt>Selected language</dt><dd><code>{attempt.selectedLanguageId}</code></dd></div>
								<div><dt>Response time</dt><dd>{attempt.responseTimeMs} ms</dd></div>
								<div><dt>Replay count</dt><dd>{attempt.replayCount}</dd></div>
							</dl>
						</li>
					{/each}
				</ol>
			{/if}
			<p><a href="/api/data-export">Export attempts and audio reports as JSON</a></p>
		</details>
		{/if}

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

	.report-confirmation {
		margin: 0 0 1rem;
		padding: 0.8rem;
		border: 1px solid #77a58f;
		border-radius: 0.5rem;
		background: #e8f4ed;
		color: #234e42;
		font-weight: 700;
	}

	.report-confirmation:focus {
		outline: 3px solid #9ac6b8;
		outline-offset: 3px;
	}

	.dev-panel {
		margin: 0 0 1rem;
		padding: 0.9rem;
		border: 1px dashed #8a7350;
		border-radius: 0.5rem;
		background: #fffaf0;
		font-size: 0.85rem;
	}

	.dev-panel summary {
		color: #6e5126;
		font-weight: 750;
		cursor: pointer;
	}

	.dev-panel p {
		margin: 0.65rem 0 0;
		color: #665b49;
	}

	.dev-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
		margin-top: 0.75rem;
	}

	.dev-actions button {
		border-color: #8a7350;
		background: #765724;
	}

	.dev-actions button:hover:not(:disabled) {
		background: #5f451b;
	}

	.dev-status {
		font-weight: 700;
	}

	.performance-summary {
		margin: 0 0 1rem;
		padding: 1rem;
		border: 1px solid #cfdbd3;
		border-radius: 0.75rem;
		background: #f7faf7;
	}

	.performance-summary h2 {
		margin: 0;
		font-size: 1.15rem;
	}

	.performance-empty,
	.overall-accuracy {
		margin: 0.65rem 0 0;
		color: #52615d;
	}

	.performance-table-wrap {
		overflow-x: auto;
		margin-top: 0.85rem;
	}

	.performance-summary table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.85rem;
		font-variant-numeric: tabular-nums;
	}

	.performance-summary caption {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
		clip-path: inset(50%);
	}

	.performance-summary th,
	.performance-summary td {
		padding: 0.55rem 0.45rem;
		border-bottom: 1px solid #dce7e0;
		text-align: right;
	}

	.performance-summary th:first-child {
		padding-left: 0;
		text-align: left;
	}

	.performance-summary th:last-child,
	.performance-summary td:last-child {
		padding-right: 0;
	}

	.performance-summary tbody tr:last-child th,
	.performance-summary tbody tr:last-child td {
		border-bottom: 0;
	}

	.persistence-error {
		margin: 0 0 1rem;
		padding: 0.8rem;
		border: 1px solid #d9a6a6;
		border-radius: 0.5rem;
		background: #fff0f0;
		color: #842727;
		font-weight: 700;
	}

	.report-audio {
		margin-top: 0.75rem;
	}

	.report-toggle,
	.cancel-report {
		border: 1px solid #9eaea5;
		color: #285c4d;
		background: #fff;
	}

	.report-toggle:hover:not(:disabled),
	.cancel-report:hover:not(:disabled) {
		background: #edf5f0;
	}

	.report-form {
		display: grid;
		gap: 0.6rem;
		margin-top: 0.75rem;
		padding: 1rem;
		border: 1px solid #cfdbd3;
		border-radius: 0.75rem;
		background: #f7faf7;
	}

	.report-form label {
		font-weight: 700;
	}

	.report-form label span {
		color: #65716e;
		font-weight: 400;
	}

	.report-form select,
	.report-form textarea {
		width: 100%;
		padding: 0.7rem;
		border: 1px solid #9eaea5;
		border-radius: 0.4rem;
		background: #fff;
		color: #172321;
		font: inherit;
	}

	.report-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
		margin-top: 0.25rem;
	}

	.attempt-events {
		margin-top: 1rem;
		padding: 0.9rem;
		border: 1px dashed #9eaea5;
		border-radius: 0.5rem;
		background: #f7faf7;
		font-size: 0.8rem;
	}

	.attempt-events summary {
		color: #35695a;
		font-weight: 700;
		cursor: pointer;
	}

	.attempt-events ol {
		margin: 0.75rem 0 0;
		padding-left: 1.25rem;
	}

	.attempt-events li + li {
		margin-top: 1rem;
	}

	.attempt-events p {
		margin: 0.6rem 0 0;
	}

	.attempt-events dl {
		display: grid;
		gap: 0.25rem;
		margin: 0.5rem 0 0;
	}

	.attempt-events dl div {
		display: grid;
		grid-template-columns: 8rem minmax(0, 1fr);
		gap: 0.5rem;
	}

	.attempt-events dt {
		font-weight: 700;
	}

	.attempt-events dd {
		min-width: 0;
		margin: 0;
		overflow-wrap: anywhere;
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
