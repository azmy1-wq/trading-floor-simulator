import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { Field, FormMessage, LevelField, text } from "../../lib/forms";
import { authApi, type Profile } from "../auth/api";
import { useAuth } from "../auth/AuthContext";

export function ProfilePage() {
  const { user, accept, updateUser } = useAuth();
  const profile = useMutation({
    mutationFn: (body: { full_name: string | null; experience_level: string }) =>
      api<Profile>("/users/me", { method: "PUT", body }),
    onSuccess: updateUser,
  });
  const password = useMutation({ mutationFn: authApi.changePassword, onSuccess: accept });
  if (!user) return null;

  return (
    <section className="narrow">
      <h1>Your profile</h1>
      <p className="muted">{user.username}, {user.email}, role: {user.role}</p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          profile.mutate({
            full_name: text(form, "full_name") || null,
            experience_level: text(form, "experience_level"),
          });
        }}
      >
        <Field label="Full name" name="full_name" autoComplete="name" maxLength={150} defaultValue={user.full_name ?? ""} />
        <LevelField defaultValue={user.experience_level} />
        <FormMessage error={profile.error} success={profile.isSuccess && "Profile saved."} />
        <button type="submit" disabled={profile.isPending}>Save</button>
      </form>

      <h2>Change your password</h2>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const element = event.currentTarget;
          const form = new FormData(element);
          password.mutate(
            { current_password: text(form, "current"), new_password: text(form, "new") },
            { onSuccess: () => element.reset() },
          );
        }}
      >
        <Field label="Current password" name="current" type="password" autoComplete="current-password" required />
        <Field
          label="New password" name="new" type="password" autoComplete="new-password" required
          minLength={10} maxLength={128} hint="At least 10 characters."
        />
        <FormMessage
          error={password.error}
          success={password.isSuccess && "Password changed. Your other devices are signed out."}
        />
        <button type="submit" disabled={password.isPending}>Change password</button>
      </form>
    </section>
  );
}
