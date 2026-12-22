import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AcervoApiError, backendSession, type BackupStatus, type Job } from "../api";
import { jobStream } from "../jobs";
import { forgetServerSettings } from "./cache";
import BackupPanel from "./BackupPanel";

const REMOTE = "https://github.com/you/acervo-backup.git";

const status = (over: Partial<BackupStatus> = {}): BackupStatus => ({
  remote: REMOTE, token: "gith…WXYZ",
  lastRun: { at: "2026-12-22T02:00:00Z", outcome: "committed", commit: "abc1234", words: 2052, pictures: 2885 },
  ...over
});

const job = (over: Partial<Job> = {}): Job => ({
  id: "job000000000001", ownerId: "owner0000000001", parentId: null, kind: "backup",
  subject: { kind: "backup", id: "backup" }, input: {}, state: "queued", trigger: "manual",
  steps: [], rerun: false, cancelRequested: false, dismissed: false, error: null, message: null,
  notBefore: null, createdAt: "2026-12-22T09:00:00.000Z", startedAt: null, finishedAt: null, ...over
});

afterEach(() => { vi.restoreAllMocks(); jobStream.stop(); forgetServerSettings(); });

describe("Settings ▸ Data ▸ Back up to git", () => {
  it("is set up with an address and a token, checked by the server before it is kept", async () => {
    vi.spyOn(backendSession, "backupStatus").mockResolvedValue(status({ remote: null, token: null, lastRun: null }));
    const saved = vi.spyOn(backendSession, "saveBackup").mockResolvedValue(status({ lastRun: null }));
    render(<BackupPanel onNotify={vi.fn()} />);

    fireEvent.click(await screen.findByRole("button", { name: "Set up…" }));
    fireEvent.change(screen.getByLabelText("Repository"), { target: { value: ` ${REMOTE} ` } });
    fireEvent.change(screen.getByLabelText("Token"), { target: { value: "github_pat_secret" } });
    fireEvent.click(screen.getByRole("button", { name: "Check and save" }));

    await waitFor(() => expect(saved).toHaveBeenCalledWith({ remote: REMOTE, token: "github_pat_secret" }));
    expect(await screen.findByText("gith…WXYZ")).toBeInTheDocument();
    expect(screen.getByText(/Not run yet/)).toBeInTheDocument();
  });

  it("keeps the form open with the server's reason when the token is refused", async () => {
    vi.spyOn(backendSession, "backupStatus").mockResolvedValue(status({ remote: null, token: null, lastRun: null }));
    vi.spyOn(backendSession, "saveBackup").mockRejectedValue(
      new AcervoApiError("github.com refused the token.", 422, "backup_refused"));
    render(<BackupPanel onNotify={vi.fn()} />);

    fireEvent.click(await screen.findByRole("button", { name: "Set up…" }));
    fireEvent.change(screen.getByLabelText("Repository"), { target: { value: REMOTE } });
    fireEvent.click(screen.getByRole("button", { name: "Check and save" }));

    expect(await screen.findByText("github.com refused the token.")).toBeInTheDocument();
    expect(screen.getByLabelText("Repository")).toBeInTheDocument();
  });

  it("changes the address without the token, which keeps the one on the server", async () => {
    vi.spyOn(backendSession, "backupStatus").mockResolvedValue(status());
    const saved = vi.spyOn(backendSession, "saveBackup").mockResolvedValue(status());
    render(<BackupPanel onNotify={vi.fn()} />);

    fireEvent.click(await screen.findByRole("button", { name: "Change" }));
    expect(screen.getByLabelText("Token")).toHaveAttribute("placeholder", "Keep the current one");
    fireEvent.click(screen.getByRole("button", { name: "Check and save" }));
    await waitFor(() => expect(saved).toHaveBeenCalledWith({ remote: REMOTE }));
  });

  it("says how the last run went, and a failure in its own words", async () => {
    vi.spyOn(backendSession, "backupStatus").mockResolvedValue(status({
      lastRun: { at: "2026-12-22T02:00:00Z", outcome: "failed", commit: null, words: null, pictures: null,
                 error: "github.com could not be reached: timed out" }
    }));
    render(<BackupPanel onNotify={vi.fn()} />);
    expect(await screen.findByText(/^Failed .*github.com could not be reached: timed out/)).toBeInTheDocument();
  });

  it("backs up now and follows the job", async () => {
    vi.spyOn(backendSession, "backupStatus").mockResolvedValue(status());
    const queued = vi.spyOn(backendSession, "enqueueJob").mockResolvedValue(job());
    render(<BackupPanel onNotify={vi.fn()} />);

    expect(await screen.findByText(/^Backed up .*2,052 words, 2,885 pictures/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back up now" }));
    await waitFor(() => expect(queued).toHaveBeenCalledWith({ kind: "backup", subject: { kind: "backup", id: "backup" } }));
    expect(await screen.findByText("Backing up now.")).toBeInTheDocument();
    act(() => { jobStream.apply(job({ state: "done", finishedAt: "2026-12-22T09:00:05.000Z" })); });
    await waitFor(() => expect(screen.getByRole("button", { name: "Back up now" })).toBeEnabled());
  });

  it("stops backing up", async () => {
    vi.spyOn(backendSession, "backupStatus").mockResolvedValue(status());
    const removed = vi.spyOn(backendSession, "removeBackup").mockResolvedValue(status({ remote: null, token: null, lastRun: null }));
    render(<BackupPanel onNotify={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: "Stop backing up" }));
    await waitFor(() => expect(removed).toHaveBeenCalled());
    expect(await screen.findByRole("button", { name: "Set up…" })).toBeInTheDocument();
  });
});
