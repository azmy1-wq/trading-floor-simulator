import { useCallback, useMemo, useState, type ReactNode } from "react";
import { useAuth } from "../auth/AuthContext";
import { AssistantPanel, type Asked } from "./AssistantPanel";
import { AssistantContext } from "./context";

/** Makes the assistant available to the header and to every page. */
export function AssistantProvider({ children }: { children: ReactNode }) {
  const { can } = useAuth();
  const isAllowed = can("learning.use");
  const [isOpen, setIsOpen] = useState(false);
  const [question, setQuestion] = useState<Asked | null>(null);
  const ask = useCallback((text: string) => {
    setIsOpen(true);
    setQuestion({ text });
  }, []);
  const value = useMemo(() => ({ isOpen, setIsOpen, ask }), [isOpen, ask]);
  return (
    <AssistantContext value={value}>
      {children}
      {isAllowed && isOpen && <AssistantPanel question={question} onClose={() => setIsOpen(false)} />}
    </AssistantContext>
  );
}
