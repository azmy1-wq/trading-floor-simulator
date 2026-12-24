import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/dates";
import { Field, FormMessage, INTERESTS, LEVELS, PasswordField, text } from "../../lib/forms";
import { setTheme, useTheme, type Theme } from "../../lib/theme";
import { Page, Panel, Segments } from "../../lib/ui";
import { authApi, type Profile } from "../auth/api";
import { useAuth } from "../auth/AuthContext";
import { checkPassword, checkRepeated } from "../auth/checks";
import { GuideProfile } from "../guide/GuidePanels";
import { Strength } from "../auth/Strength";
import { money } from "../portfolio/format";

function Preferences({ user, onSaved }: { user: Profile; onSaved: (user: Profile) => void }) {
  const save = useMutation({
    mutationFn: (body: unknown) => api<Profile>("/users/me", { method: "PUT", body }),
    onSuccess: onSaved,
  });
  return (
    <form
      className="wide-form"
      onChange={() => save.reset()}
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        save.mutate({
          full_name: text(form, "full_name").trim() || null,
          experience_level: text(form, "experience_level"),
          interests: form.getAll("interests"),
        });
      }}
    >
      <Field label="Full name" name="full_name" autoComplete="name" maxLength={150} defaultValue={user.full_name ?? ""} />
      <label className="field">
        <span>Financial experience</span>
        <select name="experience_level" defaultValue={user.experience_level}>
          {LEVELS.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      <fieldset className="tiles">
        <legend>Interests</legend>
        {INTERESTS.map(({ id, label }) => (
          <label key={id} className="check"><input type="checkbox" name="interests" value={id} defaultChecked={user.interests.includes(id)} /> {label}</label>
        ))}
      </fieldset>
      <FormMessage error={save.error} success={save.isSuccess && "Profile saved."} />
      <button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save"}</button>
    </form>
  );
}

function PasswordForm() {
  const { accept } = useAuth();
  const [values, setValues] = useState({ current: "", next: "", repeated: "" });
  const [tried, setTried] = useState(false);
  const change = useMutation({
    mutationFn: authApi.changePassword,
    onSuccess: (answer) => {
      accept(answer);
      setValues({ current: "", next: "", repeated: "" });
      setTried(false);
    },
  });
  const errors = {
    current: values.current ? undefined : "Enter your current password.",
    next: checkPassword(values.next),
    repeated: checkRepeated(values.repeated, values.next),
  };
  const field = (name: keyof typeof values) => ({
    value: values[name],
    error: tried ? errors[name] : undefined,
    maxLength: 128,
    onChange: (event: { target: { value: string } }) => {
      change.reset();
      setValues({ ...values, [name]: event.target.value });
    },
  });
  return (
    <form
      className="wide-form" noValidate
      onSubmit={(event) => {
        event.preventDefault();
        setTried(true);
        if (Object.values(errors).some(Boolean)) return;
        change.mutate({ current_password: values.current, new_password: values.next });
      }}
    >
      <PasswordField label="Current password" autoComplete="current-password" {...field("current")} />
      <PasswordField label="New password" autoComplete="new-password" {...field("next")} />
      <Strength password={values.next} />
      <PasswordField label="Confirm the new password" autoComplete="new-password" {...field("repeated")} />
      <FormMessage error={change.error} success={change.isSuccess && "Password changed. Your other devices are signed out."} />
      <button type="submit" disabled={change.isPending}>{change.isPending ? "Saving…" : "Change password"}</button>
    </form>
  );
}

export function ProfilePage() {
  const { user, updateUser } = useAuth();
  const theme = useTheme();
  if (!user) return null;
  return (
    <Page title="Your profile">
      <div className="grid">
        <Panel title="Profile and preferences" className="span-6"><Preferences user={user} onSaved={updateUser} /></Panel>
        <div className="stack span-6">
          <GuideProfile />
          <Panel title="Account">
            <dl className="lines">
              <div><dt>Username</dt><dd>{user.username}</dd></div>
              <div><dt>Email</dt><dd>{user.email}</dd></div>
              <div><dt>Role</dt><dd>{user.role}</dd></div>
              <div><dt>Member since</dt><dd>{formatDate(user.created_at)}</dd></div>
              {user.starting_capital !== null && <div><dt>Virtual capital chosen at the start</dt><dd>{money(user.starting_capital)}</dd></div>}
            </dl>
          </Panel>
          <Panel
            title="Theme"
            actions={
              <Segments<Theme> label="Theme" value={theme} onChange={setTheme} options={[{ id: "dark", label: "Dark" }, { id: "light", label: "Light" }]} />
            }
          >
            <p className="muted message">Saved in this browser.</p>
          </Panel>
          <Panel title="Password"><PasswordForm /></Panel>
        </div>
      </div>
    </Page>
  );
}
