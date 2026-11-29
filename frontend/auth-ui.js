// The app pages share this small script for signing out and expired sessions.
const logoutButton = document.querySelector("#logout");

logoutButton?.addEventListener("click", async () => {
  await fetch("/auth/logout", { method: "POST" });
  location.replace("/login");
});

// If the server says the session expired, return to the login page.
const originalFetch = window.fetch.bind(window);
window.fetch = async (...argumentsList) => {
  const response = await originalFetch(...argumentsList);
  const requestedURL = String(argumentsList[0]);

  if (response.status === 401 && !requestedURL.startsWith("/auth/")) {
    location.replace("/login");
  }

  return response;
};
