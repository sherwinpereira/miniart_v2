// Keep the existing Firebase email/password flow. If the SDK cannot load,
// the login page can display a readable message instead of throwing.
const firebaseConfig = window.FIREBASE_CONFIG;
const auth = (() => {
    try {
        if (!window.firebase || !firebaseConfig?.apiKey || !firebaseConfig?.authDomain) {
            return null;
        }
        if (!firebase.apps.length) {
            firebase.initializeApp(firebaseConfig);
        }
        return firebase.auth();
    } catch {
        return null;
    }
})();
