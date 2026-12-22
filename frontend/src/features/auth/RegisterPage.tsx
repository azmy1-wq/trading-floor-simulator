import { useMutation } from "@tanstack/react-query";
import { Link, Navigate } from "react-router";
import { Field, FormMessage, LevelField, text } from "../../lib/forms";
import { authApi, type ExperienceLevel } from "./api";
import { useAuth } from "./AuthContext";

export function RegisterPage() {
  const { user, accept } = useAuth();
  const register = useMutation({ mutationFn: authApi.register, onSuccess: accept });

  if (user) return <Navigate to="/" replace />;

  return (
    <section className="narrow">
      <h1>Create an account</h1>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          register.mutate({
            username: text(form, "username"),
            email: text(form, "email"),
            password: text(form, "password"),
            full_name: text(form, "full_name") || null,
            experience_level: text(form, "experience_level") as ExperienceLevel,
          });
        }}
      >
        <Field
          label="Username" name="username" autoComplete="username" required
          minLength={3} maxLength={50} pattern="[A-Za-z0-9_.\-]+"
          hint="Shown in rankings. Letters, digits, dot, dash and underscore."
        />
        <Field label="Email" name="email" type="email" autoComplete="email" required hint="Stored encrypted." />
        <Field label="Full name (optional)" name="full_name" autoComplete="name" maxLength={150} hint="Stored encrypted." />
        <Field
          label="Password" name="password" type="password" autoComplete="new-password" required
          minLength={10} maxLength={128} hint="At least 10 characters."
        />
        <LevelField />
        <FormMessage error={register.error} />
        <button type="submit" disabled={register.isPending}>Create account</button>
      </form>
      <p>Already registered? <Link to="/sign-in">Sign in</Link></p>
    </section>
  );
}
