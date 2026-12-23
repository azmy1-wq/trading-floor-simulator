/** Checks made while the user types. The server makes them again. */

export const PASSWORD_LENGTH = 10;

export const checkEmail = (value: string) =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) ? undefined : "Enter a complete email address, for example name@example.com.";

export const checkUsername = (value: string) =>
  /^[A-Za-z0-9_.-]{3,50}$/.test(value.trim()) ? undefined : "Use 3 to 50 letters, digits, dots, dashes or underscores.";

export const checkPassword = (value: string) =>
  value.length < PASSWORD_LENGTH ? `Use at least ${PASSWORD_LENGTH} characters.`
    : value.length > 128 ? "Use at most 128 characters."
    : undefined;

export const checkRepeated = (value: string, password: string) =>
  value !== "" && value === password ? undefined : "The two passwords are different.";

const COMMON = /(password|azerty|qwerty|123456|motdepasse|trading|simulator)/i;

/** From 1 (weak) to 4 (strong). Length counts most, then variety. */
export function strength(password: string, personal: string[] = []): { score: 1 | 2 | 3 | 4; label: string } {
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((kind) => kind.test(password)).length;
  const repeats = new Set(password).size < Math.min(6, password.length);
  const lower = password.toLowerCase();
  const guessable = COMMON.test(password) || personal.some((word) => word.length > 2 && lower.includes(word.toLowerCase()));
  if (password.length < PASSWORD_LENGTH) return { score: 1, label: `Too short: ${PASSWORD_LENGTH} characters at least` };
  if (guessable || repeats) return { score: 1, label: "Weak: easy to guess" };
  const points = (password.length >= 14 ? 1 : 0) + (password.length >= 18 ? 1 : 0) + (kinds >= 3 ? 1 : 0) + (kinds === 4 ? 1 : 0);
  if (points >= 3) return { score: 4, label: "Strong" };
  if (points >= 1) return { score: 3, label: "Good. A longer password is even better" };
  return { score: 2, label: "Fair. Add words, digits or symbols" };
}
