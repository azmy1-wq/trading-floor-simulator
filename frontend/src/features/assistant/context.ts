import { createContext, useContext } from "react";

export interface AssistantControl {
  isOpen: boolean;
  setIsOpen: (isOpen: boolean) => void;
  /** Opens the panel and sends the question. */
  ask: (question: string) => void;
}

/** Pages outside the application have no assistant: asking does nothing there. */
export const AssistantContext = createContext<AssistantControl>({ isOpen: false, setIsOpen: () => undefined, ask: () => undefined });

export const useAssistant = () => useContext(AssistantContext);
