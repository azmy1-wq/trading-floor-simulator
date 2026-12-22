import { useMutation } from "@tanstack/react-query";
import { Link, Navigate, useLocation } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { authApi } from "./api";
import { useAuth } from "./AuthContext";

export function SignInPage() {
  const { user, problem, accept } = useAuth();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";
  const signIn = useMutation({ mutationFn: authApi.signIn, onSuccess: accept });

  if (user) return <Navigate to={from} replace />;

  return (
    <section className="narrow">
      <h1>Sign in</h1>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          signIn.mutate({ email: text(form, "email"), password: text(form, "password") });
        }}
      >
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Password" name="password" type="password" autoComplete="current-password" required />
        <FormMessage error={signIn.error ?? (problem ? new Error(problem) : null)} />
        <button type="submit" disabled={signIn.isPending}>Sign in</button>
      </form>
      <p>New here? <Link to="/register">Create an account</Link></p>
    </section>
  );
}
