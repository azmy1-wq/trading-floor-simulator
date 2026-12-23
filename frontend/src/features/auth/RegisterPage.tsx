import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate } from "react-router";
import { Field, FormMessage, PasswordField } from "../../lib/forms";
import { authApi } from "./api";
import { useAuth } from "./AuthContext";
import { AuthFrame } from "./AuthFrame";
import { checkEmail, checkPassword, checkRepeated, checkUsername } from "./checks";
import { Strength } from "./Strength";

const EMPTY = { full_name: "", email: "", username: "", password: "", repeated: "", terms: false };
type Values = typeof EMPTY;
type Errors = Partial<Record<keyof Values, string>>;

const check = (values: Values): Errors => ({
  full_name: values.full_name.trim() ? undefined : "Enter your full name.",
  email: checkEmail(values.email),
  username: checkUsername(values.username),
  password: checkPassword(values.password),
  repeated: checkRepeated(values.repeated, values.password),
  terms: values.terms ? undefined : "Accept the terms to create an account.",
});

export function RegisterPage() {
  const { user, accept } = useAuth();
  const [values, setValues] = useState(EMPTY);
  // A field shows its error once the user has left it, or tried to send the form.
  const [visited, setVisited] = useState<Partial<Record<keyof Values, boolean>>>({});
  const register = useMutation({ mutationFn: authApi.register, onSuccess: accept });

  if (user) return <Navigate to={user.is_onboarded ? "/" : "/onboarding"} replace />;

  const errors = check(values);
  const field = (name: Exclude<keyof Values, "terms">) => ({
    name,
    value: values[name],
    error: visited[name] ? errors[name] : undefined,
    onChange: (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value }),
    onBlur: () => values[name] !== "" && setVisited({ ...visited, [name]: true }),
  });

  return (
    <AuthFrame title="Create your account" intro={<>Already registered? <Link to="/sign-in">Sign in</Link></>}>
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          setVisited({ full_name: true, email: true, username: true, password: true, repeated: true, terms: true });
          if (Object.values(errors).some(Boolean)) return;
          register.mutate({
            username: values.username.trim(), email: values.email.trim(), password: values.password,
            full_name: values.full_name.trim(), accept_terms: true,
          });
        }}
      >
        <Field label="Full name" autoComplete="name" maxLength={150} {...field("full_name")} />
        <Field label="Email" type="email" autoComplete="email" {...field("email")} />
        <Field label="Username" autoComplete="username" maxLength={50} hint="Other users see it in rankings." {...field("username")} />
        <PasswordField label="Password" autoComplete="new-password" maxLength={128} {...field("password")} />
        <Strength password={values.password} personal={[values.username, ...values.full_name.split(" ")]} />
        <PasswordField label="Confirm the password" autoComplete="new-password" maxLength={128} {...field("repeated")} />
        <div className="field">
          <label className="check">
            <input
              type="checkbox" checked={values.terms} aria-invalid={visited.terms && errors.terms ? true : undefined}
              onChange={(event) => setValues({ ...values, terms: event.target.checked })}
            />
            <span>I accept the <Link to="/terms" target="_blank">terms of use</Link>.</span>
          </label>
          {visited.terms && errors.terms && <small className="field-error">{errors.terms}</small>}
        </div>
        <FormMessage error={register.error} />
        <button type="submit" className="large" disabled={register.isPending}>
          {register.isPending ? "Creating your account…" : "Create account"}
        </button>
      </form>
    </AuthFrame>
  );
}
