import {
  MVP_PASSWORD,
  MVP_USERNAME,
  isValidCredentialPair,
} from "@/lib/auth";

describe("auth", () => {
  it("accepts valid credentials", () => {
    expect(isValidCredentialPair(MVP_USERNAME, MVP_PASSWORD)).toBe(true);
  });

  it("rejects invalid credentials", () => {
    expect(isValidCredentialPair("wrong", "password")).toBe(false);
    expect(isValidCredentialPair("user", "wrong")).toBe(false);
  });
});

