export type ManifestLanguage = {
	id: string;
	name: string;
};

export type ManifestClip = {
	id: string;
	languageId: string;
	source: 'fleurs';
	sourceRelease: string;
	sourceRecordId: string;
	sourcePath: string;
	durationMs: number;
	speakerKey: string;
	byteLength: number;
	sha256: string;
	license: string;
	attribution: string;
	qualification: {
		rulesVersion: string;
		decodePassed: boolean;
		durationPassed: boolean;
		silencePassed: boolean;
		clippingPassed: boolean;
		integratedLufs: number;
		truePeakDbtp: number;
		outlierFlags: string[];
	};
	normalization: {
		method: 'ffmpeg-linear-gain-v1';
		targetIntegratedLufs: number;
		maximumTruePeakDbtp: number;
		gainDb: number;
		outputSampleRateHz: number;
		outputChannels: number;
		outputCodec: 'pcm_s16le';
		byteLength: number;
		sha256: string;
		measuredIntegratedLufs: number;
		measuredTruePeakDbtp: number;
	};
};

export type AudioManifest = {
	version: 1;
	languages: ManifestLanguage[];
	clips: ManifestClip[];
};

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isNonEmptyString(value: unknown): value is string {
	return typeof value === 'string' && value.trim().length > 0;
}

function isPositiveInteger(value: unknown): value is number {
	return typeof value === 'number' && Number.isInteger(value) && value > 0;
}

function isFiniteNumber(value: unknown): value is number {
	return typeof value === 'number' && Number.isFinite(value);
}

export function validateAudioManifest(value: unknown): AudioManifest {
	if (!isRecord(value)) throw new Error('Invalid audio manifest: expected an object.');

	const errors: string[] = [];
	if (value.version !== 1) errors.push('version must be 1');

	const languages = Array.isArray(value.languages) ? value.languages : [];
	if (languages.length === 0) errors.push('languages must contain at least one entry');
	const languageIds = new Set<string>();

	languages.forEach((language, index) => {
		const path = `languages[${index}]`;
		if (!isRecord(language)) {
			errors.push(`${path} must be an object`);
			return;
		}

		if (!isNonEmptyString(language.id) || !/^[a-z]{3}$/.test(language.id)) {
			errors.push(`${path}.id must be a three-letter lowercase identifier`);
		} else if (languageIds.has(language.id)) {
			errors.push(`${path}.id duplicates ${language.id}`);
		} else {
			languageIds.add(language.id);
		}

		if (!isNonEmptyString(language.name)) errors.push(`${path}.name is required`);
	});

	const clips = Array.isArray(value.clips) ? value.clips : [];
	if (clips.length === 0) errors.push('clips must contain at least one entry');
	const clipIds = new Set<string>();

	clips.forEach((clip, index) => {
		const path = `clips[${index}]`;
		if (!isRecord(clip)) {
			errors.push(`${path} must be an object`);
			return;
		}

		if (!isNonEmptyString(clip.id) || !/^quiz-clip-\d{3}$/.test(clip.id)) {
			errors.push(`${path}.id must use the language-neutral quiz-clip-NNN format`);
		} else if (clipIds.has(clip.id)) {
			errors.push(`${path}.id duplicates ${clip.id}`);
		} else {
			clipIds.add(clip.id);
		}

		if (!isNonEmptyString(clip.languageId) || !languageIds.has(clip.languageId)) {
			errors.push(`${path}.languageId must reference a known language`);
		}
		if (clip.source !== 'fleurs') errors.push(`${path}.source must be fleurs`);
		if (!isNonEmptyString(clip.sourceRelease) || !/^[a-f0-9]{40}$/.test(clip.sourceRelease)) {
			errors.push(`${path}.sourceRelease must be a pinned commit SHA`);
		}
		if (!isNonEmptyString(clip.sourceRecordId)) errors.push(`${path}.sourceRecordId is required`);
		if (
			!isNonEmptyString(clip.sourcePath) ||
			!/^[a-z0-9_]+\/[a-z0-9_]+_\d{4}\.wav$/.test(clip.sourcePath)
		) {
			errors.push(`${path}.sourcePath must be a safe mirror WAV path`);
		}
		if (!isPositiveInteger(clip.durationMs)) errors.push(`${path}.durationMs must be positive`);
		if (!isNonEmptyString(clip.speakerKey) || !/^fleurs:[a-z_]+:[a-z0-9_-]+$/.test(clip.speakerKey)) {
			errors.push(`${path}.speakerKey must be a namespaced FLEURS speaker key`);
		}
		if (!isPositiveInteger(clip.byteLength)) errors.push(`${path}.byteLength must be positive`);
		if (!isNonEmptyString(clip.sha256) || !/^[a-f0-9]{64}$/.test(clip.sha256)) {
			errors.push(`${path}.sha256 must be a lowercase SHA-256 digest`);
		}
		if (!isNonEmptyString(clip.license)) errors.push(`${path}.license is required`);
		if (!isNonEmptyString(clip.attribution)) errors.push(`${path}.attribution is required`);

		const qualification = clip.qualification;
		if (!isRecord(qualification)) {
			errors.push(`${path}.qualification is required`);
		} else {
			if (!isNonEmptyString(qualification.rulesVersion)) {
				errors.push(`${path}.qualification.rulesVersion is required`);
			}
			for (const check of ['decodePassed', 'durationPassed', 'silencePassed', 'clippingPassed']) {
				if (qualification[check] !== true) {
					errors.push(`${path}.qualification.${check} must be true`);
				}
			}
			if (!isFiniteNumber(qualification.integratedLufs)) {
				errors.push(`${path}.qualification.integratedLufs must be finite`);
			}
			if (!isFiniteNumber(qualification.truePeakDbtp)) {
				errors.push(`${path}.qualification.truePeakDbtp must be finite`);
			}
			if (
				!Array.isArray(qualification.outlierFlags) ||
				!qualification.outlierFlags.every(isNonEmptyString)
			) {
				errors.push(`${path}.qualification.outlierFlags must contain strings`);
			}
		}

		const normalization = clip.normalization;
		if (!isRecord(normalization)) {
			errors.push(`${path}.normalization is required`);
		} else {
			if (normalization.method !== 'ffmpeg-linear-gain-v1') {
				errors.push(`${path}.normalization.method is unsupported`);
			}
			for (const field of [
				'targetIntegratedLufs',
				'maximumTruePeakDbtp',
				'gainDb',
				'measuredIntegratedLufs',
				'measuredTruePeakDbtp'
			]) {
				if (!isFiniteNumber(normalization[field])) {
					errors.push(`${path}.normalization.${field} must be finite`);
				}
			}
			if (!isPositiveInteger(normalization.outputSampleRateHz)) {
				errors.push(`${path}.normalization.outputSampleRateHz must be positive`);
			}
			if (!isPositiveInteger(normalization.outputChannels)) {
				errors.push(`${path}.normalization.outputChannels must be positive`);
			}
			if (normalization.outputCodec !== 'pcm_s16le') {
				errors.push(`${path}.normalization.outputCodec must be pcm_s16le`);
			}
			if (!isPositiveInteger(normalization.byteLength)) {
				errors.push(`${path}.normalization.byteLength must be positive`);
			}
			if (!isNonEmptyString(normalization.sha256) || !/^[a-f0-9]{64}$/.test(normalization.sha256)) {
				errors.push(`${path}.normalization.sha256 must be a lowercase SHA-256 digest`);
			}
		}
	});

	if (errors.length > 0) throw new Error(`Invalid audio manifest:\n- ${errors.join('\n- ')}`);
	return value as AudioManifest;
}
