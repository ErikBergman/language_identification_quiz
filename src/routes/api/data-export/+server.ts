import { getLocalDataStore } from '$lib/server/local-data';

import type { RequestHandler } from './$types';

export const GET: RequestHandler = () => {
	const store = getLocalDataStore();
	const body = JSON.stringify(
		{
			dataSchemaVersion: store.schemaVersion,
			exportedAt: new Date().toISOString(),
			attempts: store.listAttempts(),
			audioReports: store.listAudioReports()
		},
		null,
		2
	);

	return new Response(`${body}\n`, {
		headers: {
			'content-type': 'application/json; charset=utf-8',
			'content-disposition': 'attachment; filename="language-quiz-data.json"',
			'cache-control': 'private, no-store'
		}
	});
};
