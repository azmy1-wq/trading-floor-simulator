import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router";
import { Field, FormMessage, PasswordField, text } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { authApi } from "./api";
import { useAuth } from "./AuthContext";
import { AuthFrame } from "./AuthFrame";
import { checkEmail } from "./checks";

interface State {
  from?: string;
  notice?: string;
}

export function SignInPage() {
  const { user, problem, hasExpired, accept } = useAuth();
  const { from = "/", notice } = (useLocation().state as State | null) ?? {};
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const signIn = useMutation({ mutationFn: authApi.signIn, onSuccess: accept });

  if (user) return <Navigate to={from} replace />;

  return (
    <AuthFrame title="Sign in" intro={<>New here? <Link to="/register">Create an account</Link></>}>
      {user === undefined ? <Loading label="Restoring your session…" /> : (
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            const form = new FormData(event.currentTarget);
            const body = { email: text(form, "email").trim(), password: text(form, "password"), remember: form.has("remember") };
            const found = { email: checkEmail(body.email), password: body.password ? undefined : "Enter your password." };
            setErrors(found);
            if (!found.email && !found.password) signIn.mutate(body);
          }}
        >
          <FormMessage success={notice} />
          {hasExpired && !signIn.error && !notice && <p className="notice message">Your session has ended. Sign in again to continue.</p>}
          <Field label="Email" name="email" type="email" autoComplete="email" error={errors.email} />
          <PasswordField label="Password" name="password" autoComplete="current-password" error={errors.password} />
          <div className="between">
            <label className="check"><input type="checkbox" name="remember" defaultChecked /> Remember me for 7 days</label>
            <Link to="/forgot-password">Forgot password?</Link>
          </div>
          <FormMessage error={signIn.error ?? (problem ? new Error(problem) : null)} />
          <button type="submit" className="large" disabled={signIn.isPending}>{signIn.isPending ? "Signing in…" : "Sign in"}</button>
        </form>
      )}
    </AuthFrame>
  );
}
