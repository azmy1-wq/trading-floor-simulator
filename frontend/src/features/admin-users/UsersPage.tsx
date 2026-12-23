import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { moment } from "../../lib/dates";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { ConfirmButton, Empty, Loading, Page } from "../../lib/ui";
import { useRoles } from "../admin-roles/api";
import { useAuth } from "../auth/AuthContext";

interface UserRow {
  id: number;
  username: string;
  role: string;
  experience_level: string;
  status: "active" | "locked" | "deleted";
  created_at: string;
}

const PAGE = 50;

export function UsersPage() {
  const { user: me } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const roles = useRoles();
  const users = useQuery({
    queryKey: ["users", search, offset],
    queryFn: () =>
      api<{ total: number; items: UserRow[] }>(
        `/users?${new URLSearchParams({ search, offset: String(offset), limit: String(PAGE) })}`,
      ),
    placeholderData: keepPreviousData,
  });
  const change = useMutation({
    mutationFn: ({ id, ...body }: { id: number; role?: string; status?: string }) =>
      api<UserRow>(`/users/${id}`, { method: "PATCH", body }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["users"] }),
  });

  return (
    <Page title="Users" description="Changes apply immediately and are recorded in the audit log.">
      <div className="toolbar">
        <input
          type="search" aria-label="Search by username" placeholder="Search by username"
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setOffset(0);
          }}
        />
      </div>
      {users.isPending && <Loading />}
      {users.data?.items.length === 0 && <div className="panel"><Empty title="No account matches">Try another username.</Empty></div>}
      <FormMessage error={change.error ?? users.error ?? roles.error} />
      {users.data && (
        <>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Username</th>
                  <th scope="col">Role</th>
                  <th scope="col">Experience</th>
                  <th scope="col">Status</th>
                  <th scope="col">Registered</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {users.data.items.map((row) => {
                  const fixed = row.id === me?.id || row.status === "deleted" || change.isPending;
                  return (
                    <tr key={row.id}>
                      <th scope="row">{row.username}{row.id === me?.id && " (you)"}</th>
                      <td>
                        <select
                          aria-label={`Role of ${row.username}`}
                          value={row.role}
                          disabled={fixed}
                          onChange={(event) => change.mutate({ id: row.id, role: event.target.value })}
                        >
                          {(roles.data ?? [{ name: row.role }]).map(({ name }) => (
                            <option key={name}>{name}</option>
                          ))}
                        </select>
                      </td>
                      <td>{row.experience_level}</td>
                      <td>
                        <span className={row.status === "active" ? "badge badge-good" : "badge badge-bad"}>
                          {row.status}
                        </span>
                      </td>
                      <td>{moment(row.created_at)}</td>
                      <td>
                        {row.status === "active" ? (
                          <ConfirmButton
                            label="Lock" name={`Lock ${row.username}`} question={`Lock the account ${row.username}?`} disabled={fixed}
                            onConfirm={() => change.mutate({ id: row.id, status: "locked" })}
                          >
                            Its sessions end now, and it cannot sign in until you unlock it. Its data stays.
                          </ConfirmButton>
                        ) : (
                          <button
                            type="button" className="secondary" disabled={fixed} aria-label={`Unlock ${row.username}`}
                            onClick={() => change.mutate({ id: row.id, status: "active" })}
                          >
                            Unlock
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="pager">
            <span>{users.data.total} {users.data.total === 1 ? "account" : "accounts"}</span>
            {users.data.total > PAGE && (
              <>
                <button type="button" className="secondary" disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>
                  Previous
                </button>
                <button
                  type="button" className="secondary"
                  disabled={offset + PAGE >= users.data.total}
                  onClick={() => setOffset(offset + PAGE)}
                >
                  Next
                </button>
              </>
            )}
          </p>
        </>
      )}
    </Page>
  );
}
