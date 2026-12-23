import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { Field, FormMessage, PasswordField } from "../../lib/forms";
import { authApi } from "./api";
import { AuthFrame } from "./AuthFrame";
import { checkEmail, checkPassword, checkRepeated } from "./checks";
import { Strength } from "./Strength";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string>();
  const ask = useMutation({ mutationFn: authApi.askReset });
  return (
    <AuthFrame title="Forgot your password?" intro="Enter the email of your account. We send a link to choose a new password.">
      {ask.isSuccess ? (
        <>
          <FormMessage success="If an account uses this email, a message is on its way. The link works for 30 minutes." />
          <p className="muted">Nothing after a few minutes? Check the address, then ask again. At most three messages are sent each hour.</p>
          <p className="actions">
            <button type="button" className="secondary" onClick={() => ask.reset()}>Use another email</button>
            <Link to="/sign-in">Back to sign in</Link>
          </p>
        </>
      ) : (
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            const found = checkEmail(email);
            setError(found);
            if (!found) ask.mutate(email.trim());
          }}
        >
          <Field label="Email" name="email" type="email" autoComplete="email" value={email} error={error} onChange={(event) => setEmail(event.target.value)} />
          <FormMessage error={ask.error} />
          <button type="submit" className="large" disabled={ask.isPending}>{ask.isPending ? "Sending…" : "Send the link"}</button>
          <Link to="/sign-in">Back to sign in</Link>
        </form>
      )}
    </AuthFrame>
  );
}

/** Opened from the email. The token is after the "#", which browsers never send to a server. */
export function ResetPasswordPage() {
  const token = useLocation().hash.slice(1);
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [repeated, setRepeated] = useState("");
  const [tried, setTried] = useState(false);
  const reset = useMutation({
    mutationFn: authApi.resetPassword,
    onSuccess: () => navigate("/sign-in", { replace: true, state: { notice: "Your password is changed. Sign in with the new one." } }),
  });
  if (!token) {
    return (
      <AuthFrame title="This link is incomplete" intro="Open the link of the email again, or ask for a new one.">
        <p><Link to="/forgot-password">Ask for a new link</Link></p>
      </AuthFrame>
    );
  }
  const errors = { password: checkPassword(password), repeated: checkRepeated(repeated, password) };
  return (
    <AuthFrame title="Choose a new password" intro="Your other sessions will be signed out.">
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          setTried(true);
          if (!errors.password && !errors.repeated) reset.mutate({ token, new_password: password });
        }}
      >
        <PasswordField
          label="New password" autoComplete="new-password" maxLength={128} value={password}
          error={tried ? errors.password : undefined} onChange={(event) => setPassword(event.target.value)}
        />
        <Strength password={password} />
        <PasswordField
          label="Confirm the password" autoComplete="new-password" maxLength={128} value={repeated}
          error={tried ? errors.repeated : undefined} onChange={(event) => setRepeated(event.target.value)}
        />
        <FormMessage error={reset.error} />
        {reset.error && <Link to="/forgot-password">Ask for a new link</Link>}
        <button type="submit" className="large" disabled={reset.isPending}>{reset.isPending ? "Saving…" : "Save the new password"}</button>
      </form>
    </AuthFrame>
  );
}
