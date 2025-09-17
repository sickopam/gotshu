import { initializeApp } from "firebase/app";
import { getAnalytics } from "firebase/analytics";

const firebaseConfig = {
  apiKey: "AIzaSyCBs0R-mfU3oSXzFqEbbR4I5hswWYxhPQg",
  authDomain: "gotshu-c9334.firebaseapp.com",
  projectId: "gotshu-c9334",
  storageBucket: "gotshu-c9334.firebasestorage.app",
  messagingSenderId: "518807608471",
  appId: "1:518807608471:web:2a8929605afd6721121dd2",
  measurementId: "G-W2547J5NC7"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);
const analytics = getAnalytics(app);