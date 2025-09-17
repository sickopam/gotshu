import React, { useState, useEffect } from "react";
import Recommend from "./Recommend";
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
          {/* {(phase === "typing1" || phase === "typing2" || phase === "deleting1") && (
            <span className="cursor">|</span>
          )} */}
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

  const handleImageChange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setImage(file);
    setPreviewUrl(URL.createObjectURL(file));
    setLoading(true);
    setMatch(null);
    setRecommendations([]);

    const formData = new FormData();
    formData.append("image", file);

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
    console.log(match)
    setLoading(false);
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

      {previewUrl && (
        <div className="preview-container">
          <img src={previewUrl} className="input" style={{ maxWidth: "200px", padding: "1rem" }} />
        </div>
      )}

      {match && (
        <div className="rec-section" style={{gap:"1rem"}}>
          <h2 style={{margin:0}}>Got em.</h2>
          <a href={match.url} target="_blank" style={{color:"#E40078"}}>"{match.name}"</a>
          {/* <p><strong>Similarity:</strong> {(match.similarity * 100).toFixed(1)}%</p> */}
          <div className="price-date">
            <span>~${match.price}</span>
            <span>{dateFormat(match.release)}</span>
          </div>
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
          onChange={handleImageChange}
          style={{ display: "none" }}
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
