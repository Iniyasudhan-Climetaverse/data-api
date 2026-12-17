// Who is using the app. There is no sign-in yet, so the name is typed once on Home and kept in this browser.
// When single sign-on arrives, return the signed-in user's name from getCurrentUser() and nothing else changes.

const KEY = 'norc-dvc-user-name';

export function getCurrentUser(): string {
  try {
    return localStorage.getItem(KEY)?.trim() || 'Guest';
  } catch {
    return 'Guest';
  }
}

export function setCurrentUser(name: string): void {
  try {
    localStorage.setItem(KEY, name.trim().slice(0, 60));
  } catch {
    /* storage blocked: the name is not kept */
  }
}
