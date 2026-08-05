import { json } from '@sveltejs/kit';

import { getLocalDataStore } from '$lib/server/local-data';
import { parseAttemptEvent } from '$lib/server/local-data-validation';

import type { RequestHandler } from './$types';

export const GET: RequestHandler = () => json({ attempts: getLocalDataStore().listAttempts() });

export const POST: RequestHandler = async ({ request }) => {
	try {
		const attempt = parseAttemptEvent(await request.json());
		const created = getLocalDataStore().saveAttempt(attempt);
		return json({ attempt, created }, { status: created ? 201 : 200 });
	} catch (error) {
		return json(
			{ error: error instanceof Error ? error.message : 'Invalid attempt.' },
			{ status: 400 }
		);
	}
};
