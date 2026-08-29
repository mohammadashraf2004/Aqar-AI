"use client";

import { Check, Copy, Link2, RotateCw, Trash2, UserPlus, Users } from "lucide-react";
import { useState } from "react";

import { formatDate, normalizeError, type MemberOut, type TenantRole } from "@re/shared";

import {
  Badge,
  Button,
  Card,
  DataTable,
  Empty,
  ErrorBox,
  Input,
  Modal,
  PageHeader,
  Select,
  Skeleton,
} from "@/components/ui";
import {
  useChangeMemberRole,
  useInvitations,
  useInvite,
  useMembers,
  useReissueInvitation,
  useRemoveMember,
  useRevokeInvitation,
} from "@/lib/queries";
import { useSession } from "@/lib/session";

const ROLE_LABEL: Record<string, string> = {
  developer_admin: "Admin",
  developer_sales: "Sales",
  platform_admin: "Platform admin",
  user: "No access",
};

const ROLE_OPTIONS = [
  { value: "developer_sales", label: "Sales — inventory and leads" },
  { value: "developer_admin", label: "Admin — everything, including the team" },
];

/** An invite link exists in exactly one place: the response that created it. */
function inviteUrl(token: string): string {
  const origin = typeof window === "undefined" ? "" : window.location.origin;
  return `${origin}/invite/${token}`;
}

function CopyLink({ token }: { token: string }) {
  const [copied, setCopied] = useState(false);
  const url = inviteUrl(token);

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard is unavailable over plain http on some browsers. The input
      // below still holds the link, selected and ready to copy by hand.
      setCopied(false);
    }
  }

  return (
    <div className="rounded-lg border border-brand-500/25 bg-brand-50 p-4">
      <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-brand-700">
        <Link2 className="h-3.5 w-3.5" aria-hidden />
        Invitation link
      </p>
      <p className="mt-1.5 text-xs leading-relaxed text-ink-600">
        Send this to them yourself — we show it once and store only a hash of it. If it gets
        lost, reissue the invitation for a fresh link.
      </p>
      <div className="mt-3 flex gap-2">
        <input
          readOnly
          value={url}
          onFocus={(e) => e.currentTarget.select()}
          aria-label="Invitation link"
          className="min-w-0 flex-1 rounded-md border border-surface-200 bg-white px-3 py-2 font-mono text-xs text-ink-700 outline-none focus:border-brand-600"
        />
        <Button size="sm" icon={copied ? Check : Copy} onClick={copy}>
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
    </div>
  );
}

export default function TeamPage() {
  const { developerId, isAdmin, user } = useSession();
  const devId = developerId!;

  const members = useMembers(devId);
  const invitations = useInvitations(devId, isAdmin);

  const invite = useInvite(devId);
  const reissue = useReissueInvitation(devId);
  const revoke = useRevokeInvitation(devId);
  const changeRole = useChangeMemberRole(devId);
  const removeMember = useRemoveMember(devId);

  const [inviteOpen, setInviteOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<TenantRole>("developer_sales");
  const [freshToken, setFreshToken] = useState<string | null>(null);
  const [confirmRemove, setConfirmRemove] = useState<MemberOut | null>(null);

  // Any of the five mutations can be refused by the backend — the last-admin
  // guard, a duplicate invitation, a role change on yourself. Surface whichever
  // spoke most recently rather than swallowing it.
  const actionError =
    invite.error ?? reissue.error ?? revoke.error ?? changeRole.error ?? removeMember.error;

  function openInvite() {
    setEmail("");
    setRole("developer_sales");
    setFreshToken(null);
    invite.reset();
    setInviteOpen(true);
  }

  async function submitInvite(e: React.FormEvent) {
    e.preventDefault();
    const created = await invite.mutateAsync({ email, role });
    setFreshToken(created.token);
  }

  return (
    <div>
      <PageHeader
        title="Team"
        subtitle={
          isAdmin
            ? "Who can reach this developer's inventory, documents and leads."
            : "Who else works on this developer's inventory."
        }
        action={
          isAdmin ? (
            <Button icon={UserPlus} onClick={openInvite}>
              Invite member
            </Button>
          ) : undefined
        }
      />

      {actionError && (
        <div className="mb-5">
          <ErrorBox error={actionError} />
        </div>
      )}

      {/* ── members ─────────────────────────────────────────────────────── */}
      {members.isPending ? (
        <Skeleton className="h-40" />
      ) : members.isError ? (
        <ErrorBox error={members.error} onRetry={() => members.refetch()} />
      ) : (
        <DataTable
          rows={members.data}
          rowKey={(m) => m.id}
          columns={[
            {
              header: "Member",
              cell: (m) => (
                <div className="min-w-0">
                  <p className="truncate font-semibold text-ink-900">
                    {m.full_name ?? m.email}
                    {m.user_id === user?.id && (
                      <span className="ml-2 text-xs font-normal text-ink-400">you</span>
                    )}
                  </p>
                  {m.full_name && <p className="truncate text-xs text-ink-500">{m.email}</p>}
                </div>
              ),
            },
            {
              header: "Role",
              cell: (m) =>
                // Your own role is deliberately not editable here: the backend
                // refuses it outright, because self-demotion is how an
                // organisation locks itself out of its own tenant.
                isAdmin && m.user_id !== user?.id ? (
                  <div className="w-56">
                    <Select
                      aria-label={`Role for ${m.email}`}
                      value={m.role}
                      disabled={changeRole.isPending}
                      onChange={(e) =>
                        changeRole.mutate({
                          memberId: m.id,
                          role: e.target.value as TenantRole,
                        })
                      }
                      options={ROLE_OPTIONS}
                    />
                  </div>
                ) : (
                  <Badge tone={m.role === "developer_admin" ? "brand" : "neutral"}>
                    {ROLE_LABEL[m.role] ?? m.role}
                  </Badge>
                ),
            },
            {
              header: "Joined",
              cell: (m) => (
                <span className="text-ink-500">{m.joined_at ? formatDate(m.joined_at) : "—"}</span>
              ),
            },
            {
              header: "",
              className: "w-px",
              cell: (m) =>
                isAdmin && m.user_id !== user?.id ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    icon={Trash2}
                    aria-label={`Remove ${m.email}`}
                    onClick={() => setConfirmRemove(m)}
                  >
                    Remove
                  </Button>
                ) : null,
            },
          ]}
        />
      )}

      {/* ── pending invitations ─────────────────────────────────────────── */}
      {isAdmin && (
        <section className="mt-10">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide text-ink-500">
            Pending invitations
          </h2>
          {invitations.isPending ? (
            <Skeleton className="h-28" />
          ) : invitations.isError ? (
            <ErrorBox error={invitations.error} onRetry={() => invitations.refetch()} />
          ) : (invitations.data ?? []).length === 0 ? (
            <Empty
              icon={Users}
              title="No invitations outstanding"
              subtitle="Invite someone and their link will wait here until they accept it."
            />
          ) : (
            <DataTable
              rows={invitations.data}
              rowKey={(i) => i.id}
              columns={[
                {
                  header: "Email",
                  cell: (i) => <span className="font-medium text-ink-800">{i.email}</span>,
                },
                {
                  header: "Role",
                  cell: (i) => (
                    <Badge tone={i.role === "developer_admin" ? "brand" : "neutral"}>
                      {ROLE_LABEL[i.role] ?? i.role}
                    </Badge>
                  ),
                },
                {
                  header: "Expires",
                  cell: (i) => <span className="text-ink-500">{formatDate(i.expires_at)}</span>,
                },
                {
                  header: "Invited by",
                  cell: (i) => <span className="text-ink-500">{i.invited_by_email ?? "—"}</span>,
                },
                {
                  header: "",
                  className: "w-px whitespace-nowrap",
                  cell: (i) => (
                    <div className="flex gap-1.5">
                      <Button
                        variant="ghost"
                        size="sm"
                        icon={RotateCw}
                        loading={reissue.isPending && reissue.variables === i.id}
                        onClick={async () => {
                          const res = await reissue.mutateAsync(i.id);
                          setFreshToken(res.token);
                          setEmail(res.invitation.email);
                          setInviteOpen(true);
                        }}
                      >
                        New link
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        icon={Trash2}
                        aria-label={`Revoke the invitation for ${i.email}`}
                        loading={revoke.isPending && revoke.variables === i.id}
                        onClick={() => revoke.mutate(i.id)}
                      >
                        Revoke
                      </Button>
                    </div>
                  ),
                },
              ]}
            />
          )}
        </section>
      )}

      {/* ── invite dialog ───────────────────────────────────────────────── */}
      <Modal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title={freshToken ? "Invitation ready" : "Invite a member"}
        description={
          freshToken
            ? `${email} joins as soon as they open this link.`
            : "They'll get a link that creates their account and puts them on this team."
        }
        footer={
          freshToken ? (
            <Button onClick={() => setInviteOpen(false)}>Done</Button>
          ) : (
            <>
              <Button variant="ghost" onClick={() => setInviteOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" form="invite-form" loading={invite.isPending}>
                Send invitation
              </Button>
            </>
          )
        }
      >
        {freshToken ? (
          <CopyLink token={freshToken} />
        ) : (
          <form id="invite-form" onSubmit={submitInvite} className="space-y-4" noValidate>
            <Input
              label="Email"
              type="email"
              autoComplete="off"
              placeholder="colleague@developer.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              error={invite.error ? normalizeError(invite.error).fieldErrors.email : undefined}
              required
            />
            <Select
              label="Role"
              value={role}
              onChange={(e) => setRole(e.target.value as TenantRole)}
              options={ROLE_OPTIONS}
              hint="Admins can also invite and remove people. Sales cannot."
            />
            {invite.error && (
              <p role="alert" className="text-xs text-danger-600">
                {normalizeError(invite.error).message}
              </p>
            )}
          </form>
        )}
      </Modal>

      {/* ── remove confirmation ─────────────────────────────────────────── */}
      <Modal
        open={confirmRemove !== null}
        onClose={() => setConfirmRemove(null)}
        title="Remove from team?"
        description={
          confirmRemove
            ? `${confirmRemove.full_name ?? confirmRemove.email} loses access to this developer's inventory, documents and leads immediately.`
            : undefined
        }
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmRemove(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={removeMember.isPending}
              onClick={async () => {
                if (!confirmRemove) return;
                await removeMember.mutateAsync(confirmRemove.id);
                setConfirmRemove(null);
              }}
            >
              Remove
            </Button>
          </>
        }
      >
        <Card className="bg-surface-50">
          <p className="text-sm text-ink-600">
            Their account stays — only this team membership is withdrawn. You can invite them
            again later.
          </p>
        </Card>
      </Modal>
    </div>
  );
}
