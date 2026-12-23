import type { ReactNode } from "react";
import { Link } from "react-router";
import { BRAND } from "../../brand";
import { Logo } from "../../layout/Logo";
import { ReplayPreview } from "../landing/ReplayPreview";

/** The pages around the account: the form, and next to it the market that waits behind it. */
export function AuthFrame({ title, intro, children }: { title: string; intro?: ReactNode; children: ReactNode }) {
  return (
    <main className="auth">
      <div className="auth-form">
        <div className="between"><Link to="/" aria-label={`${BRAND.full}, start page`}><Logo /></Link></div>
        <section>
          <h1>{title}</h1>
          {intro && <p className="muted">{intro}</p>}
          {children}
        </section>
      </div>
      <aside className="auth-side">
        <h2>Practise on real past markets, with virtual money</h2>
        <p>Every price below comes from the replay that runs behind the platform.</p>
        <ReplayPreview />
      </aside>
    </main>
  );
}
