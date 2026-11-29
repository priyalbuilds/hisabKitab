// This page creates the first account, signs users in, and registers other users.
const accountForm = document.querySelector("#auth-form");
const errorMessage = document.querySelector("#auth-error");
const switchMessage = document.querySelector("#auth-switch");
let firstSetup = false;
let createAnotherAccount = false;

function updateLoginText() {
  const isCreatingAccount = firstSetup || createAnotherAccount;

  document.querySelector("#auth-eyebrow").textContent = isCreatingAccount
    ? "CREATE AN ACCOUNT"
    : "WELCOME BACK";
  document.querySelector("#auth-title").textContent = isCreatingAccount
    ? "Create your account"
    : "Sign in to Hisab Kitab";
  document.querySelector("#auth-help").textContent = isCreatingAccount
    ? "Choose a username and a password with at least 10 characters."
    : "Enter your username and password to continue.";
  document.querySelector("#auth-submit").textContent = isCreatingAccount
    ? "Create account"
    : "Sign in";
  accountForm.elements.password.autocomplete = isCreatingAccount
    ? "new-password"
    : "current-password";

  if (firstSetup) {
    switchMessage.textContent = "This first account will own your existing local records.";
  } else if (createAnotherAccount) {
    switchMessage.innerHTML = 'Already have an account? <button id="show-login" class="text-button" type="button">Sign in</button>';
    document.querySelector("#show-login").addEventListener("click", () => {
      createAnotherAccount = false;
      updateLoginText();
    });
  } else {
    switchMessage.innerHTML = 'Need another account? <button id="show-register" class="text-button" type="button">Register</button>';
    document.querySelector("#show-register").addEventListener("click", () => {
      createAnotherAccount = true;
      updateLoginText();
    });
  }
}

async function prepareLoginPage() {
  try {
    const response = await fetch("/auth/status");
    const status = await response.json();

    if (status.authenticated) {
      location.replace("/");
      return;
    }

    firstSetup = status.setup_required;
    updateLoginText();
  } catch (error) {
    errorMessage.textContent = "Could not connect. Make sure the server is running.";
  }
}

async function submitAccountForm(event) {
  event.preventDefault();
  errorMessage.textContent = "";

  const account = {
    username: accountForm.elements.username.value.trim(),
    password: accountForm.elements.password.value,
  };
  let address = "/auth/login";
  if (firstSetup) address = "/auth/setup";
  else if (createAnotherAccount) address = "/auth/register";

  try {
    const response = await fetch(address, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(account),
    });
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "Could not continue.");
    }
    location.replace("/");
  } catch (error) {
    errorMessage.textContent = error.message;
  }
}

accountForm.addEventListener("submit", submitAccountForm);
prepareLoginPage();
