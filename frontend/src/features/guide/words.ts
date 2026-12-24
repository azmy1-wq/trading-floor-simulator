import type { Words } from "./missions";

/** The texts around the steps. The names of the buttons of the application stay in English. */
export const WORDS = {
  back: { fr: "Retour", en: "Back" },
  later: { fr: "Plus tard", en: "Later" },
  quit: { fr: "Quitter", en: "Quit" },
  next: { fr: "Continuer", en: "Continue" },
  show: { fr: "Montrer", en: "Show me" },
  guide: { fr: "Guide", en: "Guide" },
  language: { fr: "Langue du guide", en: "Language of the guide" },
  // Steps that cannot go on.
  away: { fr: "Tu as changé de page. Je t’attends pour la suite.", en: "You have changed page. I am waiting for you." },
  comeBack: { fr: "Revenir", en: "Go back there" },
  loading: { fr: "La page arrive. Attends un instant.", en: "The page is coming. Wait a moment." },
  missing: { fr: "Je ne trouve pas cet élément. Tu peux continuer sans lui.", en: "I cannot find this element. You can go on without it." },
  covered: { fr: "Une fenêtre est ouverte. Ferme-la pour continuer.", en: "A window is open. Close it to go on." },
  noPortfolio: { fr: "Il te faut d’abord un portefeuille. Crée-le avec ce bouton.", en: "You need a portfolio first. Create it with this button." },
  offline: { fr: "Pas de connexion. Je t’attends : rien n’est perdu.", en: "No connection. I am waiting: nothing is lost." },
  // The map and the medals.
  map: { fr: "Carte des missions", en: "Map of missions" },
  order: { fr: "Joue dans l’ordre que tu veux.", en: "Play in the order you want." },
  play: { fr: "Jouer", en: "Play" },
  won: { fr: "réussie", en: "done" },
  success: { fr: "Mission réussie !", en: "Mission complete!" },
  toMap: { fr: "Voir la carte", en: "See the map" },
  sell: { fr: "Vendre ma position", en: "Sell my position" },
  lesson: { fr: "Première leçon", en: "First lesson" },
  explore: { fr: "Explorer seul", en: "Explore alone" },
  allDone: { fr: "Tu as toutes les médailles. Bravo !", en: "You have every medal. Well done!" },
  // The card of the dashboard.
  resumeTitle: { fr: "Ta mission t’attend", en: "Your mission is waiting" },
  resume: { fr: "Reprendre le guide", en: "Resume the guide" },
  offerTitle: { fr: "Découvre l’application avec Toro", en: "Discover the application with Toro" },
  offer: { fr: "Des missions courtes, avec de l’argent virtuel.", en: "Short missions, with virtual money." },
  seeMissions: { fr: "Voir les missions", en: "See the missions" },
  hide: { fr: "Masquer", en: "Hide" },
  // The first launch.
  ring: { fr: "Fais sonner la cloche", en: "Ring the bell" },
  start: { fr: "Appuie pour commencer", en: "Press to start" },
  opening: { fr: "Le marché ouvre !", en: "The market opens!" },
  chooseTrader: { fr: "Choisis ton trader", en: "Choose your trader" },
  level: { fr: "Tu connais la bourse ?", en: "Do you know the stock market?" },
  openSafe: { fr: "Ouvre ton coffre", en: "Open your safe" },
  yourMoney: { fr: "Ton argent virtuel", en: "Your virtual money" },
  noRisk: { fr: "Tu ne peux rien perdre de réel.", en: "You cannot lose anything real." },
  open: { fr: "Ouvrir", en: "Open" },
  changeAmount: { fr: "Changer le montant", en: "Change the amount" },
  take: { fr: "Prendre et continuer", en: "Take it and continue" },
  preparing: { fr: "Un instant…", en: "One moment…" },
} satisfies Record<string, Words>;

export const TRADERS = [
  { id: "fox", name: { fr: "Renard", en: "Fox" } },
  { id: "owl", name: { fr: "Hibou", en: "Owl" } },
  { id: "panda", name: { fr: "Panda", en: "Panda" } },
] as const;

export const LEVEL_WORDS = [
  { id: "beginner", name: { fr: "Débutant", en: "Beginner" }, detail: { fr: "Toro joue la première mission avec toi.", en: "Toro plays the first mission with you." } },
  { id: "intermediate", name: { fr: "Intermédiaire", en: "Intermediate" }, detail: { fr: "Toro est là si tu veux.", en: "Toro is there if you want." } },
  { id: "advanced", name: { fr: "Avancé", en: "Advanced" }, detail: { fr: "Tu entres directement.", en: "You go straight in." } },
] as const;
