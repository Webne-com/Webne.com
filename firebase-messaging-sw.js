/* Notícias Webne — Firebase Messaging Service Worker. Colocar na raiz do domínio. */
importScripts("https://www.gstatic.com/firebasejs/13.5.1/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/13.5.1/firebase-messaging-compat.js");
firebase.initializeApp({
 apiKey:"AIzaSyDW-syWJkEnZfsEh_iArw2f_jBp6I5t4kc",
 authDomain:"noticias-webne.firebaseapp.com",
 projectId:"noticias-webne",
 storageBucket:"noticias-webne.firebasestorage.app",
 messagingSenderId:"1042794837570",
 appId:"1:1042794837570:web:d010f7cc2fcf9a15badfdb"
});
firebase.messaging();
// Notificações com payload `notification` são apresentadas automaticamente pelo SDK.
// O envio exige um backend autorizado; nunca colocar chaves privadas neste ficheiro.
