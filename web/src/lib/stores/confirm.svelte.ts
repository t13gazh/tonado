/**
 * One "are you sure?" for the whole app, asked as a question you can await.
 *
 * Usage:
 *   import { askConfirm } from '$lib/stores/confirm.svelte';
 *   if (!(await askConfirm({ title: t('general.confirm_delete'),
 *                           confirmLabel: t('general.delete'),
 *                           destructive: true }))) return;
 *
 * Why a store and not a dialog per page: five places asked, each with the
 * browser's `confirm()`, and each call site was one line. A component needs
 * state, a handler and markup, so replacing one line with eight — five times
 * over — is how five dialogs that drift apart get built. The container sits in
 * the root layout, like the toasts, and the call site keeps its one line.
 *
 * Exactly one question at a time. A second one while the first is open is a
 * mistake somewhere (a dialog is modal, nobody can trigger two), so it is
 * refused with "no" rather than queued — queueing would ask a question whose
 * context is long gone.
 */

export interface ConfirmRequest {
	/** The question, in one line. */
	title: string;
	/** What happens on yes. Left out when the title says it all. */
	body?: string;
	/** Names the action, never "OK". */
	confirmLabel: string;
	cancelLabel: string;
	/** Red button, and the focus rests on cancel. */
	destructive?: boolean;
}

interface Pending extends ConfirmRequest {
	resolve: (answer: boolean) => void;
}

let pending = $state<Pending | null>(null);

/** The open question, or null. Read by the container in the root layout. */
export function getConfirm(): ConfirmRequest | null {
	return pending;
}

export function askConfirm(request: ConfirmRequest): Promise<boolean> {
	if (pending) return Promise.resolve(false);
	return new Promise<boolean>((resolve) => {
		pending = { ...request, resolve };
	});
}

export function answerConfirm(answer: boolean): void {
	const open = pending;
	if (!open) return;
	// Cleared first: the resolved caller may ask the next question right away.
	pending = null;
	open.resolve(answer);
}
