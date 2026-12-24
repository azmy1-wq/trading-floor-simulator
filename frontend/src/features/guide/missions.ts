import { adminSections, isUnder, sections } from "../../navigation";
import type { Market } from "../market/api";
import type { Language } from "./api";
import { find, isPressed, valueOf, type Ticket } from "./screen";
import { lastOrder, received } from "./signals";

export type Words = Record<Language, string>;

export type MissionId =
  | "buy" | "sell" | "watch" | "agent" | "prediction" | "strategy" | "proposal"
  | "risk" | "stress" | "insurance" | "lesson" | "assistant" | "scenario" | "card";

/** What the guide can see at one moment. */
export interface World {
  pathname: string;
  market: Market | undefined;
  ticket: Ticket | null;
  /** The user has pressed the framed element during this step. */
  tapped: boolean;
}

export interface Step {
  id: string;
  /** Sentences of 15 words at most: a test counts them. */
  text: Words | ((world: World) => Words);
  /** `data-guide` names. The first one that is visible gets the frame. */
  target?: string[] | ((world: World) => string[]);
  /** The step takes place there. Elsewhere, the guide proposes to come back. */
  page?: string;
  /** The action is really done. Without it, the step is only to be read. */
  done?: (world: World) => boolean;
  /** An action is expected, but the user may also go on without it. */
  canSkip?: (world: World) => boolean;
  /** When the first is false, the guide goes back to the step named after it. */
  needs?: [(world: World) => boolean, string][];
  /** After a reload or on another device: the step to go to when the first is true. */
  resume?: [(world: World) => boolean, string];
  /** A second answer, which leads to another step or another mission. */
  other?: { label: Words; step?: string; mission?: MissionId };
  /** Nothing before this step may be done again: "Back" opens the map. */
  isBarrier?: boolean;
  /** Only for a special case, or a change of page: "Back" does not stop on it. */
  isPassing?: boolean;
}

export interface Mission {
  id: MissionId;
  zone: keyof typeof ZONES;
  title: Words;
  medal: Words;
  /** Said on the screen of the medal. */
  result: Words;
  permission: string;
  steps: Step[];
}

export const ZONES = {
  trading: { fr: "Trading", en: "Trading" },
  ai: { fr: "Intelligence artificielle", en: "Artificial intelligence" },
  risk: { fr: "Risque et banque", en: "Risk and banking" },
  insurance: { fr: "Assurance", en: "Insurance" },
  learn: { fr: "Apprendre", en: "Learn" },
} satisfies Record<string, Words>;

const w = (fr: string, en: string): Words => ({ fr, en });

/** The meaning, in French, of the English names on the buttons. */
const MEANING: Record<string, string> = {
  "/dashboard": "vue d’ensemble", "/market": "les marchés", "/trade": "acheter et vendre", "/portfolio": "ce que tu possèdes",
  "/watchlist": "ta liste à suivre", "/agent": "ton robot", "/predictions": "les prédictions", "/explain": "les explications",
  "/strategies": "essais de stratégies", "/recommendations": "les propositions", "/risk": "ton risque", "/stress": "tests des banques",
  "/insurance": "le prix d’une assurance", "/insurance/quotes": "les contrats", "/learn": "apprendre", "/learn/scenarios": "crises passées",
  "/card": "ta carte",
};

/** Leads to a page through the real menu: the bar of a phone, its menu, or the sidebar and the tabs. */
function goTo(path: string): Step {
  const section = [...sections, ...adminSections].find(({ pages }) => pages.some((page) => page.path === path));
  const label = section?.pages.find((page) => page.path === path)?.label ?? path;
  const first = section?.pages[0]?.path ?? path;
  const tab = `page:${path}`;
  return {
    id: `go${path.replaceAll("/", "-")}`,
    isPassing: true,
    target: [tab, `page:${first}`, "menu"],
    text: () => {
      const meaning = MEANING[path] ?? "";
      const name = find(tab)?.textContent.trim();
      if (name) return w(`Touche ${name} (${meaning}).`, `Press ${name}.`);
      if (find(`page:${first}`)) return w(`Touche ${section?.label}. ${label} (${meaning}) est dedans.`, `Press ${section?.label}. ${label} is inside.`);
      return w(`Touche Menu, puis ${section?.label}.`, `Press Menu, then ${section?.label}.`);
    },
    done: ({ pathname }) => (path === "/trade" || path === "/learn/scenarios" ? isUnder(path, pathname) : pathname === path),
  };
}

const order = (side: "buy" | "sell") => {
  const last = lastOrder();
  return last?.side === side ? last.status : undefined;
};
const isFilled = (side: "buy" | "sell") => order(side) === "filled";
const inWindow = () => find("order-verdict") !== null || find("order-cancel") !== null;
const quantity = () => Number(valueOf("quantity"));
const holds = ({ ticket }: World) => (ticket?.held ?? 0) > 0;

/** A small quantity, for a cash too small for one share: about 10% of it, with one figure, such as 0.1. */
export function smallQuantity({ cash, price }: Pick<Ticket, "cash" | "price">): string {
  const wanted = (cash * 0.1) / price;
  if (!(wanted >= 0.0001)) return "0.0001";
  const unit = 10 ** Math.floor(Math.log10(wanted));
  return String(Number((Math.floor(wanted / unit + 1e-9) * unit).toFixed(4)));
}
/** 10% of the cash does not pay for one share. */
const isSmall = ({ ticket }: World) => ticket !== null && ticket.cash * 0.98 * 0.1 < ticket.price;
const isReasonable = ({ ticket }: World) => ticket !== null && quantity() > 0 && quantity() * ticket.price <= ticket.cash * 0.2;

const spy = ({ market }: World) => market?.quotes.find(({ symbol }) => symbol === "SPY");

/** From the choice of SPY to the confirmation: the same path to buy and to sell. */
const chooseSpy: Step = {
  id: "spy", page: "/trade", target: ["asset-picker"],
  text: (world) => (world.market && !spy(world)
    ? w("SPY n’est pas disponible. Choisis une autre action dans la liste, puis continue.", "SPY is not available. Choose another share in the list, then go on.")
    : w("Ouvre la liste Asset (actif) et choisis SPY.", "Open the Asset list and choose SPY.")),
  done: ({ ticket }) => ticket?.symbol === "SPY",
  canSkip: (world) => world.market !== undefined && !spy(world),
};

/** The agent buys alone in its own portfolio: the user must be in theirs. */
const choosePortfolio: Step = {
  id: "own-portfolio", isPassing: true, page: "/trade", target: ["portfolio-picker"],
  text: w("Ce portefeuille est celui de ton robot. Choisis le tien dans la liste Portfolio.", "This portfolio belongs to your robot. Choose yours in the Portfolio list."),
  done: ({ ticket }) => ticket !== null && ticket.purpose !== "agent",
};

const waitForMarket: Step = {
  id: "closed", isPassing: true, page: "/trade", target: ["instrument"],
  text: w("SPY n’est pas échangé aujourd’hui. Ici, un jour dure deux minutes : attends un peu.", "SPY is not traded today. Here, a day lasts two minutes: wait a little."),
  done: (world) => spy(world)?.is_trading !== false,
  canSkip: () => true,
};

const REVIEW_PROBLEMS = {
  offline: w("Connexion perdue. Vérifie ton réseau, puis touche encore ce bouton.", "Connection lost. Check your network, then press this button again."),
  closed: w("Cet actif n’est pas échangé aujourd’hui. Attends deux minutes, puis touche encore ce bouton.", "This asset is not traded today. Wait two minutes, then press this button again."),
};

function reviewSteps(side: "buy" | "sell", amount: string): Step[] {
  const isBuy = side === "buy";
  const done = () => isFilled(side);
  const window: Step["needs"] = [[inWindow, "review"]];
  return [
    {
      id: "review", page: "/trade", target: ["review"],
      text: ({ ticket }) => {
        const status = order(side);
        if (status === "offline" || status === "closed") return REVIEW_PROBLEMS[status];
        const name = `Review: ${side} ${ticket?.symbol ?? "SPY"}`;
        return isBuy
          ? w(`Touche ${name} (vérifier l’achat). Rien n’est encore acheté.`, `Press ${name}. Nothing is bought yet.`)
          : w(`Touche ${name} (vérifier la vente). Rien n’est encore vendu.`, `Press ${name}. Nothing is sold yet.`);
      },
      done: () => done() || inWindow(),
      needs: [
        // The connection was lost after a confirmation, and the purchase had arrived.
        ...(isBuy ? [[(world: World) => !(order("buy") === "offline" && holds(world)), "own"] as [(world: World) => boolean, string]] : []),
        [({ ticket }) => ticket === null || isPressed("type-market"), isBuy ? "type" : amount],
        [({ ticket }) => ticket === null || quantity() > 0, amount],
      ],
    },
    {
      id: "refused", isPassing: true, target: ["order-verdict"],
      text: isBuy
        ? w("Achat refusé : il est trop gros pour ton argent. Touche Change the order (changer l’ordre).", "Purchase refused: it is too large for your money. Press Change the order.")
        : w("Vente refusée. Touche Change the order (changer l’ordre), puis choisis Max.", "Sale refused. Press Change the order, then choose Max."),
      done: () => done() || order(side) !== "refused",
      needs: [[inWindow, amount]],
    },
    {
      id: "check-amount", target: ["order-amount"], done, canSkip: () => true, needs: window,
      text: isBuy
        ? w("Amount (montant) : c’est le prix total de ton achat.", "Amount: the total price of your purchase.")
        : w("Amount (montant) : c’est l’argent que la vente te rapporte.", "Amount: the money that the sale gives you."),
    },
    {
      id: "check-fees", target: ["order-fees"], done, canSkip: () => true, needs: window,
      text: w("Commission : un petit prix à payer pour chaque ordre.", "Commission: a small price to pay for each order."),
    },
    {
      id: "check-risk", target: ["order-verdict"], done, canSkip: () => true, needs: window,
      text: w("Ici, l’application dit si l’ordre est trop risqué. Accepted veut dire accepté.", "Here, the application says if the order is too risky."),
    },
    {
      id: "confirm", target: ["order-confirm"], done,
      needs: [[inWindow, "review"], [() => order(side) !== "refused", "refused"]],
      text: () => {
        const status = order(side);
        if (status === "offline") {
          return w("Connexion perdue. Touche encore ce bouton : l’ordre ne compte qu’une fois.", "Connection lost. Press this button again: the order counts only once.");
        }
        if (status === "closed") return w("L’actif vient de fermer. Touche Cancel (annuler), puis attends deux minutes.", "The asset has just closed. Press Cancel, then wait two minutes.");
        return isBuy
          ? w("À toi de décider. Touche Confirm the purchase (confirmer l’achat).", "It is your decision. Press Confirm the purchase.")
          : w("À toi de décider. Touche Confirm the sale (confirmer la vente).", "It is your decision. Press Confirm the sale.");
      },
      resume: isBuy ? undefined : [({ ticket }) => ticket !== null && ticket.held === 0, "go-dashboard"],
    },
  ];
}

/** After a reload, a purchase already carried out must not be done twice. */
const boughtAlready: Step["resume"] = [holds, "own"];
const withResume = (steps: Step[]): Step[] => steps.map((step) => ({ ...step, resume: step.resume ?? boughtAlready }));

const read = (id: string, page: string, target: string, text: Words): Step => ({ id, page, target: [target], text });

export const MISSIONS: Mission[] = [
  {
    id: "buy", zone: "trading", permission: "trading.use",
    title: w("Ton premier achat", "Your first purchase"),
    medal: w("Premier achat", "First purchase"),
    result: w("Tu possèdes maintenant une petite part de grandes entreprises.", "You now own a small part of large companies."),
    steps: [
      { id: "welcome", text: w("Tu as de l’argent virtuel. Tu ne peux rien perdre de réel.", "You have virtual money. You cannot lose anything real.") },
      goTo("/dashboard"),
      read("total", "/dashboard", "total-value", w("Total value (valeur totale) : tout ce que tu as, argent et achats.", "Total value: all you have, cash and purchases.")),
      read("cash", "/dashboard", "available-cash", w("Available cash (argent disponible) : ce que tu peux encore dépenser.", "Available cash: what you can still spend.")),
      goTo("/trade"),
      chooseSpy,
      choosePortfolio,
      read("fund", "/trade", "instrument", w("SPY est un fonds qui suit 500 grandes entreprises américaines.", "SPY is a fund that follows 500 large American companies.")),
      read("price", "/trade", "instrument", w("Voici son prix. Il monte et descend tout le temps.", "Here is its price. It goes up and down all the time.")),
      waitForMarket,
      {
        id: "own", isPassing: true, page: "/trade", target: ["ticket"],
        text: ({ ticket }) => w(`Tu as déjà ${ticket?.symbol ?? "SPY"}. Tu peux aller voir, ou en acheter encore un peu.`, `You already own ${ticket?.symbol ?? "SPY"}. Go and see it, or buy a little more.`),
        done: (world) => world.ticket !== null && !holds(world),
        canSkip: holds,
        other: { label: w("Voir Portfolio", "See Portfolio"), step: "go-portfolio" },
      },
      ...withResume([
        {
          id: "side", page: "/trade", target: ["side-buy"],
          text: w("Touche Buy (acheter).", "Press Buy."),
          done: ({ tapped }) => isFilled("buy") || inWindow() || (tapped && isPressed("side-buy")),
          canSkip: () => isPressed("side-buy"),
        },
        {
          id: "type", page: "/trade", target: ["type-market"],
          text: ({ market }) => (market?.clock && market.clock.status !== "running"
            ? w("Touche Market : acheter maintenant. Le marché est en pause, mais l’achat marche au dernier prix.", "Press Market: buy now. The market is paused, but orders work at the last price.")
            : w("Touche Market : acheter maintenant, au prix actuel.", "Press Market: buy now, at the current price.")),
          done: ({ tapped }) => isFilled("buy") || inWindow() || (tapped && isPressed("type-market")),
          canSkip: () => isPressed("type-market"),
          needs: [[({ ticket }) => ticket === null || isPressed("side-buy"), "side"]],
        },
        {
          id: "amount", page: "/trade",
          target: (world) => [isSmall(world) && world.tapped ? "quantity" : "part-10"],
          text: (world) => {
            if (!isSmall(world) || !world.tapped || !world.ticket) {
              return w("Touche 10%. On n’utilise qu’une petite partie de son argent.", "Press 10%. We only use a small part of our money.");
            }
            const small = smallQuantity(world.ticket);
            return w(`10% ne paie pas une part entière. Écris ${small} dans Quantity (quantité).`, `10% does not pay for a whole share. Write ${small} in Quantity.`);
          },
          // A typed quantity is never judged while the user is still writing it.
          done: (world) => isFilled("buy") || inWindow() || (!isSmall(world) && world.tapped && quantity() > 0),
          canSkip: isReasonable,
          needs: [[({ ticket }) => ticket === null || isPressed("side-buy"), "side"]],
        },
        ...reviewSteps("buy", "amount"),
      ]),
      { ...goTo("/portfolio"), isBarrier: true },
      {
        id: "position", page: "/portfolio", target: ["position:SPY", "positions"],
        text: w("Voici ta position : c’est ce que tu as acheté.", "Here is your position: what you have bought."),
      },
      {
        id: "gain", page: "/portfolio", target: ["gain:SPY", "positions"],
        text: w("Voici ton gain ou ta perte. Un petit moins est normal : ce sont les frais.", "Here is your profit or loss. A small minus is normal: these are the costs."),
      },
    ],
  },
  {
    id: "sell", zone: "trading", permission: "trading.use",
    title: w("Vendre ma position", "Sell my position"),
    medal: w("Première vente", "First sale"),
    result: w("Tu sais acheter et vendre : c’est la base du trading.", "You can buy and sell: this is the base of trading."),
    steps: [
      { id: "welcome", text: w("Vendre, c’est échanger tes parts contre de l’argent virtuel.", "To sell is to exchange your shares for virtual money.") },
      goTo("/trade"),
      chooseSpy,
      choosePortfolio,
      waitForMarket,
      {
        id: "nothing", isPassing: true, page: "/trade", target: ["ticket"],
        text: ({ ticket }) => w(`Tu n’as pas encore ${ticket?.symbol ?? "SPY"}. Fais d’abord ton premier achat.`, `You do not own ${ticket?.symbol ?? "SPY"} yet. Make your first purchase before.`),
        done: holds,
        other: { label: w("Aller acheter", "Go and buy"), mission: "buy" },
      },
      {
        id: "side", page: "/trade", target: ["side-sell"],
        text: w("Touche Sell (vendre).", "Press Sell."),
        done: ({ tapped }) => isFilled("sell") || inWindow() || (tapped && isPressed("side-sell")),
        canSkip: () => isPressed("side-sell"),
        resume: [({ ticket }) => ticket?.held === 0, "go-dashboard"],
      },
      {
        id: "amount", page: "/trade", target: ["part-100"],
        text: w("Garde Market, puis touche Max : vendre tout ce que tu as.", "Keep Market, then press Max: sell all you have."),
        done: ({ tapped }) => isFilled("sell") || inWindow() || (tapped && quantity() > 0),
        canSkip: ({ ticket }) => ticket !== null && quantity() > 0 && quantity() <= ticket.held,
        needs: [[({ ticket }) => ticket === null || isPressed("side-sell"), "side"]],
      },
      ...reviewSteps("sell", "amount"),
      { ...goTo("/dashboard"), isBarrier: true },
      read("cash", "/dashboard", "available-cash", w("Ton argent virtuel est revenu ici, moins les frais.", "Your virtual money is back here, minus the costs.")),
    ],
  },
  {
    id: "watch", zone: "trading", permission: "market.read",
    title: w("Suivre un actif", "Follow an asset"),
    medal: w("Bon observateur", "Good observer"),
    result: w("Ta liste garde les prix qui t’intéressent.", "Your list keeps the prices that interest you."),
    steps: [
      goTo("/market"),
      {
        id: "open", target: ["asset:AAPL", "asset:SPY"],
        text: w("Touche AAPL : c’est Apple, le fabricant de l’iPhone.", "Press AAPL: this is Apple, the maker of the iPhone."),
        done: ({ pathname }) => pathname.startsWith("/market/"),
      },
      {
        id: "star", page: "/market", target: ["watch"],
        text: w("Touche Add to watchlist (ajouter à ma liste).", "Press Add to watchlist."),
        done: ({ tapped }) => tapped && isPressed("watch"),
        canSkip: () => isPressed("watch"),
      },
      goTo("/watchlist"),
      read("list", "/watchlist", "watchlist", w("Voici ta liste. Reviens ici pour voir ces prix d’un coup d’œil.", "Here is your list. Come back here to see these prices at a glance.")),
    ],
  },
  {
    id: "agent", zone: "ai", permission: "agent.use",
    title: w("Lancer mon agent IA", "Start my AI agent"),
    medal: w("Mon premier agent", "My first agent"),
    result: w("Ton agent continue seul, avec son propre argent virtuel.", "Your agent goes on alone, with its own virtual money."),
    steps: [
      { id: "welcome", text: w("Un agent IA est un robot. Il achète et vend seul, avec de l’argent virtuel.", "An AI agent is a robot. It buys and sells alone, with virtual money.") },
      goTo("/agent"),
      {
        id: "create", page: "/agent", target: ["agent-create"],
        text: w("Touche Create and start my agent (créer et lancer mon agent).", "Press Create and start my agent."),
        done: () => find("agent-state") !== null,
      },
      {
        id: "decision", page: "/agent",
        target: () => (find("agent-explain") ? ["agent-explain"] : ["agent-filter-2", "agent-state"]),
        text: () => {
          if (find("agent-explain")) return w("Voici ses décisions. Touche Explain (expliquer) sur l’une d’elles.", "Here are its decisions. Press Explain on one of them.");
          if (find("agent-filter-2") && !isPressed("agent-filter-2")) return w("Touche All (tout) pour voir toutes ses décisions. Elles arrivent en quelques secondes.", "Press All to see all its decisions. They arrive in a few seconds.");
          return w("Ton agent réfléchit. Ses décisions arrivent en quelques secondes.", "Your agent is thinking. Its decisions arrive in a few seconds.");
        },
        done: () => find("agent-why") !== null,
        canSkip: () => find("agent-explain") === null,
      },
      {
        id: "why", page: "/agent", target: ["agent-why"],
        text: w("L’agent dit pourquoi il a décidé. Il peut se tromper, comme tout le monde.", "The agent says why it decided. It can be wrong, like everybody."),
        // No decision yet, so nothing to explain.
        done: () => find("agent-why") === null,
        canSkip: () => true,
      },
      read("stop", "/agent", "agent-switch", w("Stop the agent (arrêter l’agent) : ce bouton l’arrête quand tu veux.", "Stop the agent: this button stops it when you want.")),
    ],
  },
  {
    id: "prediction", zone: "ai", permission: "market.read",
    title: w("Comprendre une prédiction", "Understand a prediction"),
    medal: w("Esprit critique", "Critical mind"),
    result: w("Tu sais lire une prédiction, et en douter.", "You can read a prediction, and doubt it."),
    steps: [
      goTo("/predictions"),
      read("table", "/predictions", "predictions", w("Pour chaque actif, l’IA estime la chance que son prix monte en cinq jours.", "For each asset, the AI estimates the chance of a rise in five days.")),
      { id: "doubt", page: "/predictions", text: w("Près de 50%, l’IA ne sait pas. Ce n’est jamais un conseil.", "Close to 50%, the AI does not know. It is never advice.") },
      goTo("/explain"),
      read("reasons", "/explain", "explanation", w("Chaque barre montre une raison. À droite, elle aide la hausse. À gauche, elle la freine.", "Each bar shows a reason. To the right, it helps a rise. To the left, it slows it.")),
    ],
  },
  {
    id: "strategy", zone: "ai", permission: "backtests.use",
    title: w("Tester une stratégie", "Test a strategy"),
    medal: w("Stratège", "Strategist"),
    result: w("Tester sur le passé aide, mais ne garantit rien pour demain.", "A test on the past helps, but promises nothing for tomorrow."),
    steps: [
      { id: "welcome", text: w("Une stratégie est une règle pour acheter et vendre. On l’essaie sur d’anciens prix.", "A strategy is a rule to buy and sell. We try it on old prices.") },
      goTo("/strategies"),
      {
        id: "run", page: "/strategies", target: ["strategy-run"],
        text: w("Tout est déjà rempli. Touche Run the test (lancer l’essai).", "Everything is already filled in. Press Run the test."),
        done: () => received("strategy"),
      },
      read("result", "/strategies", "strategy-result", w("Chaque courbe montre une stratégie. Buy and hold veut dire acheter et garder.", "Each curve shows a strategy. Buy and hold means buy once and keep.")),
    ],
  },
  {
    id: "proposal", zone: "ai", permission: "trading.use",
    title: w("Demander une proposition", "Ask for a proposal"),
    medal: w("Bien conseillé", "Well advised"),
    result: w("L’IA propose, et c’est toujours toi qui décides.", "The AI proposes, and you always decide."),
    steps: [
      goTo("/recommendations"),
      read("profile", "/recommendations", "risk-profile", w("Choisis ton profil. Prudent protège ton argent, audacieux accepte plus de risque.", "Choose your profile. A careful one protects your money, a bold one accepts more risk.")),
      {
        id: "ask", page: "/recommendations", target: ["proposal-ask"],
        text: w("Touche Ask for a proposal (demander une proposition).", "Press Ask for a proposal."),
        done: () => received("proposal"),
      },
      read("read", "/recommendations", "proposal", w("Voici comment partager ton argent. Rien n’est acheté sans ton accord.", "Here is how to share your money. Nothing is bought without your agreement.")),
    ],
  },
  {
    id: "risk", zone: "risk", permission: "trading.use",
    title: w("Mesurer mon risque", "Measure my risk"),
    medal: w("Œil prudent", "Careful eye"),
    result: w("Partager son argent entre plusieurs actifs réduit le risque.", "Sharing your money between several assets lowers the risk."),
    steps: [
      goTo("/risk"),
      read("value", "/risk", "risk-value", w("Ce montant est une grosse perte possible en un jour. Elle est rare.", "This amount is a possible large loss in one day. It is rare.")),
      read("exposure", "/risk", "risk-exposure", w("Ici, tu vois où est ton argent. Trop au même endroit, c’est risqué.", "Here, you see where your money is. Too much in one place is risky.")),
    ],
  },
  {
    id: "stress", zone: "risk", permission: "stress.use",
    title: w("Mettre une banque en crise", "Put a bank in a crisis"),
    medal: w("Gardien des banques", "Guardian of the banks"),
    result: w("Tu as fait un stress test, comme les autorités bancaires.", "You ran a stress test, as banking authorities do."),
    steps: [
      { id: "welcome", text: w("Un stress test imagine une crise. On regarde si les banques résistent.", "A stress test imagines a crisis. We see if the banks resist.") },
      goTo("/stress"),
      {
        id: "run", page: "/stress", target: ["stress-run"],
        text: w("Les banques et les crises sont déjà choisies. Touche Run the stress test (lancer le test).", "The banks and the crises are already chosen. Press Run the stress test."),
        done: () => received("stress"),
      },
      read("result", "/stress", "stress-result", w("Le capital est la réserve d’une banque. S’il devient trop bas, elle est en danger.", "Capital is the reserve of a bank. If it gets too low, the bank is in danger.")),
    ],
  },
  {
    id: "insurance", zone: "insurance", permission: "actuarial.use",
    title: w("Calculer une prime", "Calculate a premium"),
    medal: w("Jeune assureur", "Young insurer"),
    result: w("Tu sais d’où vient le prix d’une assurance auto.", "You know where the price of a car insurance comes from."),
    steps: [
      { id: "welcome", text: w("Une prime est le prix d’une assurance. Elle dépend du risque du conducteur.", "A premium is the price of an insurance. It depends on the risk of the driver.") },
      goTo("/insurance"),
      {
        id: "model", page: "/insurance", target: ["model-train"],
        text: w("Touche Train the model : l’ordinateur apprend avec d’anciens contrats.", "Press Train the model: the computer learns from past contracts."),
        done: () => find("product-save") !== null || find("quote-link") !== null,
      },
      {
        id: "product", page: "/insurance", target: ["product-save"],
        text: w("Crée ton assurance. Touche Save the product (enregistrer le produit).", "Create your insurance. Press Save the product."),
        done: () => find("quote-link") !== null,
      },
      goTo("/insurance/quotes"),
      {
        id: "quote", page: "/insurance/quotes", target: ["quote-run"],
        text: w("Un conducteur est déjà décrit. Touche Calculate the premium (calculer la prime).", "A driver is already described. Press Calculate the premium."),
        done: () => received("quote"),
      },
      read("result", "/insurance/quotes", "quote-result", w("Voici le prix pour ce conducteur, et les raisons de ce prix.", "Here is the price for this driver, and the reasons for it.")),
    ],
  },
  {
    id: "lesson", zone: "learn", permission: "learning.use",
    title: w("Première leçon", "First lesson"),
    medal: w("Bon élève", "Good student"),
    result: w("Une leçon par jour, et ta série grandit.", "One lesson a day, and your streak grows."),
    steps: [
      goTo("/learn"),
      {
        id: "start", target: ["lesson-start"],
        text: w("Touche ce bouton pour ouvrir une leçon courte.", "Press this button to open a short lesson."),
        done: ({ pathname }) => pathname.startsWith("/learn/videos/"),
      },
      {
        id: "watch", page: "/learn/videos", target: ["slide-next", "lesson-seen", "player"],
        text: w("Lis chaque page. Touche la flèche pour passer à la suivante, jusqu’à la fin.", "Read each page. Press the arrow for the next one, until the end."),
        done: () => find("lesson-watched") !== null,
        canSkip: () => true,
      },
      {
        id: "quiz", page: "/learn/videos", target: ["quiz"],
        text: w("Réponds au quiz, puis touche Check my answers (vérifier mes réponses).", "Answer the quiz, then press Check my answers."),
        done: () => received("quiz"),
        canSkip: () => true,
      },
    ],
  },
  {
    id: "assistant", zone: "learn", permission: "learning.use",
    title: w("Parler à l’assistant", "Talk to the assistant"),
    medal: w("Curieux", "Curious"),
    result: w("Pose-lui tes questions, depuis toutes les pages.", "Ask it your questions, from every page."),
    steps: [
      {
        id: "open", target: ["assistant"],
        text: w("Touche l’étoile : c’est l’assistant. Il répond à tes questions.", "Press the star: this is the assistant. It answers your questions."),
        done: () => find("assistant-questions") !== null,
      },
      {
        id: "ask", target: ["assistant-questions"],
        text: w("Touche une de ces questions, déjà écrites pour toi.", "Press one of these questions, already written for you."),
        done: () => received("assistant"),
        needs: [[() => find("assistant-questions") !== null, "open"]],
      },
      {
        id: "answer", target: ["assistant-answers"],
        text: w("Voici sa réponse. Il explique, mais ne donne pas de conseil pour investir.", "Here is its answer. It explains, but gives no investment advice."),
      },
    ],
  },
  {
    id: "scenario", zone: "learn", permission: "learning.use",
    title: w("Vivre une crise passée", "Live a past crisis"),
    medal: w("Sang-froid", "Cool head"),
    result: w("Tu peux jouer les semaines suivantes quand tu veux.", "You can play the next weeks when you want."),
    steps: [
      goTo("/learn/scenarios"),
      {
        id: "play", target: ["scenario-play"],
        text: w("Touche Play (jouer). Ce jeu ne touche pas à ton argent.", "Press Play. This game does not touch your money."),
        done: ({ pathname }) => pathname.startsWith("/learn/scenarios/"),
      },
      read("split", "/learn/scenarios", "scenario-split", w("Partage ton argent : actions, obligations (prêts) et or. Le reste attend en cash.", "Share your money: shares, bonds (loans) and gold. The rest waits in cash.")),
      {
        id: "week", page: "/learn/scenarios", target: ["scenario-week"],
        text: w("Touche ce bouton pour vivre une semaine.", "Press this button to live one week."),
        done: () => received("scenario"),
      },
      read("news", "/learn/scenarios", "scenario-news", w("Voici les nouvelles de la semaine, et leur effet sur les prix.", "Here is the news of the week, and its effect on prices.")),
    ],
  },
  {
    id: "card", zone: "learn", permission: "learning.use",
    title: w("Ma carte de démo", "My demo card"),
    medal: w("Carte en main", "Card in hand"),
    result: w("Tes leçons peuvent remplir cette carte de crédit fictif.", "Your lessons can fill this card with pretend credit."),
    steps: [
      goTo("/card"),
      read("see", "/card", "card", w("Voici ta carte de démonstration. Elle ne marche dans aucun vrai magasin.", "Here is your demo card. It works in no real shop.")),
      {
        id: "freeze", page: "/card", target: ["card-freeze"],
        text: w("Touche Freeze the card (bloquer la carte). C’est utile si tu la perds.", "Press Freeze the card. It is useful if you lose it."),
        done: ({ tapped }) => tapped && find("card-freeze")?.getAttribute("aria-checked") === "true",
        canSkip: () => find("card-freeze")?.getAttribute("aria-checked") === "true",
      },
      {
        id: "unfreeze", page: "/card", target: ["card-freeze"],
        text: w("Touche encore pour la débloquer.", "Press again to unfreeze it."),
        done: ({ tapped }) => tapped && find("card-freeze")?.getAttribute("aria-checked") === "false",
        canSkip: () => find("card-freeze")?.getAttribute("aria-checked") === "false",
      },
    ],
  },
];

export const missionOf = (id: MissionId) => MISSIONS.find((mission) => mission.id === id);
/** The missions that the role allows, with their number on the map. */
export const allowedMissions = (can: (permission: string) => boolean) => MISSIONS.filter(({ permission }) => can(permission));
