import React, { useState, useEffect } from "react";
import Recommend from "./Recommend";
import BudgetForm from "./Budget";
import "./App.css";
import BullsEye from "./assets/bull.svg?react";
import "./assets/fonts/Rock_Salt/RockSalt-Regular.ttf";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

function Typewriter() {
  const [phase, setPhase] = useState("typing1");
  const [text, setText] = useState("");
  const [charIndex, setCharIndex] = useState(0);

  useEffect(() => {
    let timer;
    const text1 = "Need shoes?";
    const text2 = "I GotShu.";
    const final = "GotShu";

    switch (phase) {
      case "typing1":
        timer = setTimeout(() => {
          setText(text1.substring(0, charIndex + 1));
          setCharIndex(charIndex + 1);
          if (charIndex + 1 === text1.length) {
            setTimeout(() => {
              setPhase("deleting1");
              setCharIndex(text1.length);
            }, 800);
          }
        }, 80);
        break;

      case "deleting1":
        timer = setTimeout(() => {
          setText(text1.substring(0, charIndex - 1));
          setCharIndex(charIndex - 1);
          if (charIndex - 1 === 0) {
            setPhase("typing2");
            setCharIndex(0);
          }
        }, 40);
        break;

      case "typing2":
        timer = setTimeout(() => {
          setText(text2.substring(0, charIndex + 1));
          setCharIndex(charIndex + 1);
          if (charIndex + 1 === text2.length) {
            setTimeout(() => setPhase("fade"), 1000);
          }
        }, 80);
        break;

      case "fade":
        setText(final);
        setTimeout(() => setPhase("deleting2"), 500);
        break;

      default:
        break;
    }

    return () => clearTimeout(timer);
  }, [phase, charIndex]);

  return (
    <h2 className={`typewriter ${phase === "fade" ? "centered-final" : ""}`}>
      {phase === "fade" ? (
        <>
          <span className="fade-out">I </span>GotShu<span className="fade-out">.</span>
        </>
      ) : (
        <>
          {text}
        </>
      )}
    </h2>
  );
}

function App() {
  const [image, setImage] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [match, setMatch] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showBudgetForm, setShowBudgetForm] = useState(false);
  const [pendingFile, setPendingFile] = useState(null);

  const handleImageSelect = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setPendingFile(file);
    setShowBudgetForm(true);
  };

  const handleBudgetSubmit = async (budgetValue) => {
    if (!pendingFile) return;

    setImage(pendingFile);
    setPreviewUrl(URL.createObjectURL(pendingFile));
    setShowBudgetForm(false);
    setLoading(true);
    setMatch(null);
    setRecommendations([]);

    const formData = new FormData();
    formData.append("image", pendingFile);
    if (budgetValue && budgetValue > 0) {
      formData.append("budget", budgetValue);
    }

    try {
      const response = await fetch(`${BACKEND_URL}/api/recommend`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const text = await response.text();
        throw new Error(`HTTP ${response.status}: ${text}`);
      }

      const data = await response.json();
      if (data.error) {
        alert("Backend error: " + data.error);
      } else {
        setMatch(data.match);
        setRecommendations(data.recommendations || []);
      }
    } catch (err) {
      console.error("Request failed:", err);
      alert("Error: " + err.message);
    }

    setLoading(false);
    setPendingFile(null);
  };

  const handleBudgetCancel = () => {
    setShowBudgetForm(false);
    setPendingFile(null);
    document.getElementById("fileInput").value = "";
  };

  function dateFormat(dateString) {
    if (!dateString) return "N/A";
    const date = new Date(dateString);
    return date.toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
    });
  }

  return (
    <div id="main" style={{ fontFamily: "RockSalt" }}>
      <div className="top">
        <Typewriter />
      </div>

      {showBudgetForm && (
        <BudgetForm
          onSubmit={handleBudgetSubmit}
          onCancel={handleBudgetCancel}
        />
      )}

      {previewUrl && (
        <div className="preview-container">
          <img src={previewUrl} className="input" style={{ maxWidth: "200px", padding: "1rem" }} />
        </div>
      )}

      {match && (
        <div className="rec-section" style={{gap:"1rem"}}>
          <h2 style={{margin:0}}>Got em.</h2>
          <a href={match.url} target="_blank" style={{color:"#E40078"}}>"{match.name}"</a>
          <div className="price-date">
            <span>~${match.price}</span>
            <span>{dateFormat(match.release)}</span>
          </div>
        </div>
      )}

      {!match && recommendations.length > 0 && (
        <div className="rec-section" style={{gap:"1rem"}}>
          <h2 style={{margin:0, color:"#666"}}>No exact match in your budget</h2>
          <p style={{margin:0, fontSize:"0.9rem", color:"#888"}}>Check out these similar options below</p>
        </div>
      )}

      {(match || recommendations.length > 0) && (
        <div className="rec-section">
          <h2>Recommendations:</h2>
          <div className="rec-list">
            {recommendations.map((item, i) => (
              <Recommend key={i} sneaker={item} />
            ))}
          </div>
        </div>
      )}

      <div className="upload-wrapper">
        <input
          type="file"
          id="fileInput"
          accept="image/*"
          onChange={handleImageSelect}
          style={{ display: "none" }}
          disabled={loading}
        />
        <label htmlFor="fileInput" className="upload-icon">
          <BullsEye />
        </label>
        <h4>{loading ? "Checkin.." : "click to scope a jpeg"}</h4>
      </div>
    </div>
  );
}

export default App;