import { json } from '@sveltejs/kit';

import { getLocalDataStore } from '$lib/server/local-data';
import { parseAudioReport } from '$lib/server/local-data-validation';

import type { RequestHandler } from './$types';

export const GET: RequestHandler = () =>
	json({ audioReports: getLocalDataStore().listAudioReports() });

export const POST: RequestHandler = async ({ request }) => {
	try {
		const audioReport = parseAudioReport(await request.json());
		const created = getLocalDataStore().saveAudioReport(audioReport);
		return json({ audioReport, created }, { status: created ? 201 : 200 });
	} catch (error) {
		return json(
			{ error: error instanceof Error ? error.message : 'Invalid audio report.' },
			{ status: 400 }
		);
	}
};
