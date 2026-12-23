import { strength } from "./checks";

export function Strength({ password, personal }: { password: string; personal?: string[] }) {
  if (password === "") return null;
  const { score, label } = strength(password, personal);
  return (
    <div className={`strength strength-${score}`}>
      {[1, 2, 3, 4].map((step) => <span key={step} className={step <= score ? "on" : undefined} aria-hidden="true" />)}
      <small role="status">Password strength: {label}</small>
    </div>
  );
}
