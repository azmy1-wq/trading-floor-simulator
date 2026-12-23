import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { Loading, Page } from "../../lib/ui";
import { usePermissions, useRoles, type Role } from "./api";

export function RolesPage() {
  const queryClient = useQueryClient();
  const roles = useRoles();
  const permissions = usePermissions();
  const save = useMutation({
    mutationFn: ({ role, codes }: { role: Role; codes: string[] }) =>
      api<Role>(`/roles/${role.id}/permissions`, { method: "PUT", body: { permissions: codes } }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["roles"] }),
  });

  return (
    <Page title="Roles and permissions" description="A tick is saved immediately. The menu of a signed-in user follows after a page reload.">
      {(roles.isPending || permissions.isPending) && <Loading />}
      <FormMessage error={save.error ?? roles.error ?? permissions.error} />
      {roles.data && permissions.data && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Permission</th>
                {roles.data.map((role) => <th key={role.id} scope="col">{role.name}</th>)}
              </tr>
            </thead>
            <tbody>
              {permissions.data.map(({ code, description }) => (
                <tr key={code}>
                  <th scope="row">{description}</th>
                  {roles.data.map((role) => {
                    const codes = role.permissions.map((permission) => permission.code);
                    const granted = codes.includes(code);
                    return (
                      <td key={role.id}>
                        <input
                          type="checkbox"
                          aria-label={`${role.name}: ${description}`}
                          checked={granted}
                          disabled={save.isPending}
                          onChange={() =>
                            save.mutate({
                              role,
                              codes: granted ? codes.filter((other) => other !== code) : [...codes, code],
                            })
                          }
                        />
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Page>
  );
}
