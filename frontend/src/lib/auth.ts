export const AUTH_STORAGE_KEY = "pm-authenticated";
export const AUTH_USERNAME_KEY = "pm-username";
export const MVP_USERNAME = "user";
export const MVP_PASSWORD = "password";

export const isValidCredentialPair = (username: string, password: string) =>
  username === MVP_USERNAME && password === MVP_PASSWORD;
