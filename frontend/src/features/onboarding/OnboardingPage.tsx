import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate, useNavigate } from "react-router";
import { Logo } from "../../layout/Logo";
import { api } from "../../lib/api";
import { Field, FormMessage, INTERESTS, LEVELS } from "../../lib/forms";
import { Failure, Loading } from "../../lib/ui";
import type { ExperienceLevel, Profile } from "../auth/api";
import { useAuth } from "../auth/AuthContext";
import { money } from "../portfolio/format";

interface Limits {
  smallest: number;
  largest: number;
  default: number;
}

const STEPS = ["Profile", "Experience", "Interests", "Capital", "Confirm"];
const PROPOSED = [10_000, 50_000, 100_000, 250_000, 1_000_000];

export function OnboardingPage() {
  const { user, updateUser } = useAuth();
  const limits = useQuery({ queryKey: ["onboarding"], queryFn: () => api<Limits>("/onboarding"), enabled: Boolean(user) });
  if (user === undefined) return <main className="onboarding"><Loading label="Restoring your session…" /></main>;
  if (user === null) return <Navigate to="/sign-in" replace />;
  if (user.is_onboarded) return <Navigate to="/" replace />;
  return (
    <main className="onboarding">
      <Logo />
      {limits.isPending && <Loading />}
      <Failure error={limits.error} onRetry={() => void limits.refetch()} />
      {limits.data && <Questions user={user} limits={limits.data} onDone={updateUser} />}
    </main>
  );
}

function Questions({ user, limits, onDone }: { user: Profile; limits: Limits; onDone: (user: Profile) => void }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [step, setStep] = useState(0);
  const [name, setName] = useState(user.full_name ?? "");
  const [level, setLevel] = useState<ExperienceLevel>(user.experience_level);
  const [interests, setInterests] = useState<string[]>([]);
  const [capital, setCapital] = useState(String(limits.default));
  const [error, setError] = useState<string>();
  const save = useMutation({
    mutationFn: () =>
      api<Profile>("/onboarding", {
        method: "POST",
        body: { full_name: name.trim() || null, experience_level: level, interests, starting_capital: capital },
      }),
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ["portfolios"] });
      onDone(saved);
      void navigate("/dashboard", { replace: true });
    },
  });

  const amount = Number(capital);
  const problems = [
    name.trim() ? undefined : "Enter your full name.",
    undefined,
    interests.length > 0 ? undefined : "Choose at least one interest.",
    amount >= limits.smallest && amount <= limits.largest
      ? undefined : `Choose an amount between ${money(limits.smallest)} and ${money(limits.largest)}.`,
    undefined,
  ];
  const go = (next: number) => {
    setError(undefined);
    setStep(next);
  };

  return (
    <>
      <ol className="progress" aria-label="Steps">
        {STEPS.map((title, index) => (
          <li key={title} className={index < step ? "done" : undefined} aria-current={index === step ? "step" : undefined}>{title}</li>
        ))}
      </ol>
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          const problem = problems[step];
          if (problem) setError(problem);
          else if (step < STEPS.length - 1) go(step + 1);
          else save.mutate();
        }}
      >
        {step === 0 && (
          <>
            <h1>Welcome, {user.username}</h1>
            <p className="muted">Five short steps to prepare your trading desk. You can change your answers later in your profile.</p>
            <Field label="Full name" autoComplete="name" maxLength={150} value={name} onChange={(event) => setName(event.target.value)} hint="Stored encrypted. Only you see it." />
          </>
        )}
        {step === 1 && (
          <>
            <h1>How well do you know financial markets?</h1>
            <p className="muted">The courses proposed first depend on your answer.</p>
            <fieldset className="tiles" aria-label="Financial experience">
              {LEVELS.map(({ id, label, detail }) => (
                <label key={id} className="tile">
                  <input type="radio" name="level" value={id} checked={level === id} onChange={() => setLevel(id)} />
                  <span><strong>{label}</strong><span>{detail}</span></span>
                </label>
              ))}
            </fieldset>
          </>
        )}
        {step === 2 && (
          <>
            <h1>What do you want to work on?</h1>
            <p className="muted">Choose one or more. These markets come first on the markets page.</p>
            <fieldset className="tiles" aria-label="Investment preferences">
              {INTERESTS.map(({ id, label }) => (
                <label key={id} className="tile">
                  <input
                    type="checkbox" checked={interests.includes(id)}
                    onChange={() => setInterests(interests.includes(id) ? interests.filter((other) => other !== id) : [...interests, id])}
                  />
                  <span><strong>{label}</strong></span>
                </label>
              ))}
            </fieldset>
          </>
        )}
        {step === 3 && (
          <>
            <h1>Choose your virtual capital</h1>
            <p className="muted">Your first portfolio starts with it. A smaller amount makes each choice count more. It is not real money.</p>
            <Field
              label="Virtual capital (USD)" type="number" min={limits.smallest} max={limits.largest} step="any" value={capital}
              onChange={(event) => setCapital(event.target.value)}
            />
            <div className="actions" role="group" aria-label="Usual amounts">
              {PROPOSED.filter((value) => value >= limits.smallest && value <= limits.largest).map((value) => (
                <button key={value} type="button" className="secondary" aria-pressed={amount === value} onClick={() => setCapital(String(value))}>
                  ${value.toLocaleString("en-US")}
                </button>
              ))}
            </div>
          </>
        )}
        {step === 4 && (
          <>
            <h1>Ready to start</h1>
            <p className="muted">Check your answers, then open your trading desk.</p>
            <dl className="lines panel">
              <div><dt>Full name</dt><dd>{name}</dd></div>
              <div><dt>Experience</dt><dd>{LEVELS.find(({ id }) => id === level)?.label}</dd></div>
              <div><dt>Interests</dt><dd>{INTERESTS.filter(({ id }) => interests.includes(id)).map(({ label }) => label).join(", ")}</dd></div>
              <div className="total"><dt>Virtual capital</dt><dd>{money(amount)}</dd></div>
            </dl>
          </>
        )}
        {error && <p role="alert" className="message message-bad">{error}</p>}
        <FormMessage error={save.error} />
        <div className="between">
          {step > 0 ? <button type="button" className="secondary large" onClick={() => go(step - 1)}>Back</button> : <span />}
          <button type="submit" className="large" disabled={save.isPending}>
            {step < STEPS.length - 1 ? "Continue" : save.isPending ? "Opening your desk…" : "Enter the platform"}
          </button>
        </div>
      </form>
    </>
  );
}
