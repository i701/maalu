import { zodResolver } from "@hookform/resolvers/zod";
import Button from "@mui/material/Button";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { useSheet } from "#/lib/sheet";
import { useAction } from "#/lib/use-action";
import {
	bmlConnectionSchema,
	bmlSignInSchema,
	connectBmlFn,
	finishBmlSignInFn,
	startBmlSignInFn,
} from "#/server/bank-connections";
import type { BmlSignInStart } from "#/types/api";
import FormDialog from "../FormDialog";
import FormTextField from "../FormTextField";

/** Start a BML sign-in on the server: its link and sealed note, or why it could not start (Maalu
 * not reached included). */
function beginSignIn(done: (started: BmlSignInStart | null, error: string | null) => void) {
	startBmlSignInFn().then(
		(res) => done(res.ok ? res.data : null, res.ok ? null : res.error),
		() => done(null, "Could not reach Maalu to start the sign-in. Try Start again"),
	);
}

/**
 * Connect BML through its own sign-in: open BML's sign-in from here in a browser signed in to BML
 * Internet Banking, then paste back the address it ends on, and Maalu does the rest on the server
 * (`POST /bank-connections/bml/sign-in`, then `.../finish`). Or, for a device id and refresh token
 * from `just bml-link`, paste those. Maalu never sees the BML password or the authenticator secret.
 */
export default function ConnectBmlDialog({ onClose }: { onClose: () => void }) {
	const { run, pending, error } = useAction();
	const sheet = useSheet(onClose);
	const [withToken, setWithToken] = useState(false);
	// the sign-in started for this dialog: BML's link, and the sealed note finishing it needs
	const [started, setStarted] = useState<BmlSignInStart | null>(null);
	const [startError, setStartError] = useState<string | null>(null);
	// the newest sign-in started: an older one answering late must not replace it, or Connect
	// would send BML's address with the other sign-in's note
	const attempt = useRef(0);
	const signIn = useForm({
		resolver: zodResolver(bmlSignInSchema),
		defaultValues: { address: "" },
	});
	const token = useForm({
		resolver: zodResolver(bmlConnectionSchema),
		defaultValues: { device_id: "", refresh_token: "" },
	});

	/** The answer for sign-in number `mine`, kept only while it is the newest one. */
	const answer = (mine: number) => (begun: BmlSignInStart | null, failed: string | null) => {
		if (mine !== attempt.current) return;
		setStarted(begun);
		setStartError(failed);
	};

	useEffect(() => {
		const mine = ++attempt.current;
		beginSignIn((begun, failed) => {
			if (mine !== attempt.current) return;
			setStarted(begun);
			setStartError(failed);
		});
		return () => {
			attempt.current += 1; // closed: whatever answers now is nobody's
		};
	}, []);

	function startAgain() {
		setStarted(null);
		setStartError(null);
		signIn.reset();
		beginSignIn(answer(++attempt.current));
	}

	async function finish(values: z.output<typeof bmlSignInSchema>) {
		if (!started) return;
		const data = { link: started.link, address: values.address };
		if (await run(() => finishBmlSignInFn({ data }))) sheet.close();
	}

	async function connect(values: z.output<typeof bmlConnectionSchema>) {
		if (await run(() => connectBmlFn({ data: values }))) sheet.close();
	}

	return (
		<FormDialog
			title="Connect BML"
			error={error ?? (withToken ? null : startError)}
			pending={pending}
			onSubmit={withToken ? token.handleSubmit(connect) : signIn.handleSubmit(finish)}
			sheet={sheet}
			fullWidth
			submitLabel="Connect"
			submitDisabled={!withToken && !started}
		>
			{withToken ? (
				<Stack sx={{ gap: 2 }}>
					<Typography variant="body2" sx={{ color: "text.secondary" }}>
						Paste the device id and refresh token <code>just bml-link</code> printed on the Maalu
						server. Maalu tries them at once and keeps them encrypted. Don&apos;t use this refresh
						token anywhere else: BML may replace it.
					</Typography>
					<FormTextField
						control={token.control}
						name="device_id"
						label="Device id"
						autoComplete="off"
						slotProps={{ htmlInput: { spellCheck: false } }}
					/>
					<FormTextField
						control={token.control}
						name="refresh_token"
						label="Refresh token"
						autoComplete="off"
						multiline
						minRows={3}
						slotProps={{ htmlInput: { spellCheck: false } }}
					/>
					<Button
						size="small"
						sx={{ alignSelf: "flex-start", ml: -1 }}
						onClick={() => setWithToken(false)}
					>
						Sign in to BML instead
					</Button>
				</Stack>
			) : (
				<Stack sx={{ gap: 2 }}>
					<Typography variant="body2" sx={{ color: "text.secondary" }}>
						1. Sign in to BML Internet Banking in this browser, on BML&apos;s own site, then open
						BML&apos;s sign-in for Maalu:
					</Typography>
					<Stack direction="row" sx={{ gap: 1, flexWrap: "wrap" }}>
						<Button
							variant="contained"
							component="a"
							href={started?.url}
							target="_blank"
							rel="noopener noreferrer"
							disabled={!started}
						>
							Open BML sign-in
						</Button>
						<Button onClick={startAgain}>Start again</Button>
					</Stack>
					<Typography variant="body2" sx={{ color: "text.secondary" }}>
						2. BML then opens a page at app.bankofmaldives.com.mv that may not load: that is fine.
						Copy its whole address and paste it here within a few minutes.
					</Typography>
					<FormTextField
						control={signIn.control}
						name="address"
						label="The address BML ended on"
						placeholder="https://app.bankofmaldives.com.mv/oauth/mobile-callback?code=…"
						autoComplete="off"
						multiline
						minRows={2}
						slotProps={{ htmlInput: { spellCheck: false } }}
					/>
					<Typography variant="caption" sx={{ color: "text.secondary" }}>
						Do this on a computer: on a phone with BML&apos;s app, that address may open the app
						instead. Your password and code stay on BML&apos;s site; Maalu keeps a token that can
						read your accounts but not move money.
					</Typography>
					<Button
						size="small"
						sx={{ alignSelf: "flex-start", ml: -1 }}
						onClick={() => setWithToken(true)}
					>
						Use a device id and refresh token instead
					</Button>
				</Stack>
			)}
		</FormDialog>
	);
}
