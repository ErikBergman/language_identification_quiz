export type InventorySource = {
	name: 'Glottolog';
	version: string;
	accessedAt: string;
	downloadUrl: string;
	dataUrl: string;
	dataSha256: string;
	license: 'CC-BY-4.0';
	attribution: string;
};

export type InventoryAudioVariety = {
	source: 'FLEURS';
	locale: string;
	description: string;
};

export type InventoryLanguage = {
	id: string;
	displayName: string;
	glottologName: string;
	glottocode: string;
	iso639_3: string;
	glottologLevel: 'language' | 'dialect';
	recordUrl: string;
	varietyNotes: string[];
	audioVariety: InventoryAudioVariety | null;
};

export type LanguageInventory = {
	version: 1;
	idPolicy: string;
	source: InventorySource;
	languages: InventoryLanguage[];
};

type ManifestLanguageReference = {
	id: string;
	name: string;
};

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isNonEmptyString(value: unknown): value is string {
	return typeof value === 'string' && value.trim().length > 0;
}

export function validateLanguageInventory(value: unknown): LanguageInventory {
	if (!isRecord(value)) throw new Error('Invalid language inventory: expected an object.');

	const errors: string[] = [];
	if (value.version !== 1) errors.push('version must be 1');
	if (!isNonEmptyString(value.idPolicy)) errors.push('idPolicy is required');

	const source = value.source;
	if (!isRecord(source)) {
		errors.push('source is required');
	} else {
		if (source.name !== 'Glottolog') errors.push('source.name must be Glottolog');
		if (!isNonEmptyString(source.version)) errors.push('source.version is required');
		if (!isNonEmptyString(source.accessedAt) || !/^\d{4}-\d{2}-\d{2}$/.test(source.accessedAt)) {
			errors.push('source.accessedAt must be an ISO date');
		}
		for (const field of ['downloadUrl', 'dataUrl', 'attribution']) {
			if (!isNonEmptyString(source[field])) errors.push(`source.${field} is required`);
		}
		if (!isNonEmptyString(source.dataSha256) || !/^[a-f0-9]{64}$/.test(source.dataSha256)) {
			errors.push('source.dataSha256 must be a lowercase SHA-256 digest');
		}
		if (source.license !== 'CC-BY-4.0') errors.push('source.license must be CC-BY-4.0');
	}

	const languages = Array.isArray(value.languages) ? value.languages : [];
	if (languages.length !== 10) errors.push('languages must contain exactly 10 entries');
	const ids = new Set<string>();
	const glottocodes = new Set<string>();
	const isoCodes = new Set<string>();

	languages.forEach((language, index) => {
		const path = `languages[${index}]`;
		if (!isRecord(language)) {
			errors.push(`${path} must be an object`);
			return;
		}

		if (!isNonEmptyString(language.id) || !/^[a-z]{3}$/.test(language.id)) {
			errors.push(`${path}.id must be a stable three-letter lowercase identifier`);
		} else if (ids.has(language.id)) {
			errors.push(`${path}.id duplicates ${language.id}`);
		} else {
			ids.add(language.id);
		}

		for (const field of ['displayName', 'glottologName']) {
			if (!isNonEmptyString(language[field])) errors.push(`${path}.${field} is required`);
		}

		if (!isNonEmptyString(language.glottocode) || !/^[a-z]{4}\d{4}$/.test(language.glottocode)) {
			errors.push(`${path}.glottocode must be a Glottocode`);
		} else if (glottocodes.has(language.glottocode)) {
			errors.push(`${path}.glottocode duplicates ${language.glottocode}`);
		} else {
			glottocodes.add(language.glottocode);
		}

		if (!isNonEmptyString(language.iso639_3) || !/^[a-z]{3}$/.test(language.iso639_3)) {
			errors.push(`${path}.iso639_3 must be a lowercase ISO 639-3 code`);
		} else if (isoCodes.has(language.iso639_3)) {
			errors.push(`${path}.iso639_3 duplicates ${language.iso639_3}`);
		} else {
			isoCodes.add(language.iso639_3);
		}

		if (language.glottologLevel !== 'language' && language.glottologLevel !== 'dialect') {
			errors.push(`${path}.glottologLevel must be language or dialect`);
		}
		if (
			!isNonEmptyString(language.recordUrl) ||
			language.recordUrl !== `https://glottolog.org/resource/languoid/id/${language.glottocode}`
		) {
			errors.push(`${path}.recordUrl must resolve the declared Glottocode`);
		}
		if (!Array.isArray(language.varietyNotes) || !language.varietyNotes.every(isNonEmptyString)) {
			errors.push(`${path}.varietyNotes must contain strings`);
		} else if (language.varietyNotes.length === 0) {
			errors.push(`${path}.varietyNotes must document the variety decision`);
		}

		if (language.audioVariety !== null) {
			if (!isRecord(language.audioVariety)) {
				errors.push(`${path}.audioVariety must be an object or null`);
			} else {
				if (language.audioVariety.source !== 'FLEURS') {
					errors.push(`${path}.audioVariety.source must be FLEURS`);
				}
				if (!isNonEmptyString(language.audioVariety.locale)) {
					errors.push(`${path}.audioVariety.locale is required`);
				}
				if (!isNonEmptyString(language.audioVariety.description)) {
					errors.push(`${path}.audioVariety.description is required`);
				}
			}
		}
	});

	if (errors.length > 0) throw new Error(`Invalid language inventory:\n- ${errors.join('\n- ')}`);
	return value as LanguageInventory;
}

export function validateManifestLanguagesAgainstInventory(
	manifestLanguages: ManifestLanguageReference[],
	inventory: LanguageInventory
): void {
	const inventoryById = new Map(
		inventory.languages.map((language) => [language.id, language.displayName])
	);
	const errors = manifestLanguages.flatMap((language) => {
		const inventoryName = inventoryById.get(language.id);
		if (inventoryName === undefined) return [`missing inventory language ${language.id}`];
		if (inventoryName !== language.name) {
			return [`${language.id} is named ${JSON.stringify(inventoryName)} in the inventory but ${JSON.stringify(language.name)} in the audio manifest`];
		}
		return [];
	});

	if (errors.length > 0) {
		throw new Error(`Audio manifest does not match language inventory:\n- ${errors.join('\n- ')}`);
	}
}
