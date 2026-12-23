import { useEffect, useRef, useState } from "react";
import {
  BarChart3,
  BookOpen,
  Brain,
  CalendarDays,
  GraduationCap,
  Layers,
  LayoutDashboard,
  ListChecks,
  LoaderCircle,
  Play,
  Search,
  Settings,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import api from "./services/api";
import AnalyticsSection from "./components/AnalyticsSection";
import DashboardSection from "./components/DashboardSection";
import FlashcardsSection from "./components/FlashcardsSection";
import LectureDetails from "./components/LectureDetails";
import LecturesSection from "./components/LecturesSection";
import MemorySection from "./components/MemorySection";
import QuizSection from "./components/QuizSection";
import RevisionSection from "./components/RevisionSection";
import SettingsSection from "./components/SettingsSection";
import YouTubeSection from "./components/YouTubeSection";
import "./App.css";

const navigation = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "lectures", label: "My Lectures", icon: BookOpen },
  { id: "flashcards", label: "Flashcards", icon: Layers },
  { id: "quizzes", label: "Quizzes", icon: ListChecks },
  { id: "analytics", label: "Learning Analytics", icon: BarChart3 },
  { id: "memory", label: "Learning Memory", icon: Brain },
  { id: "revision", label: "Revision Plan", icon: CalendarDays },
  { id: "youtube", label: "YouTube Learning", icon: Play },
];

function App() {
  const fileInputRef = useRef(null);
  const [activeSection, setActiveSection] = useState("dashboard");
  const [loading, setLoading] = useState(false);
  const [selectedLecture, setSelectedLecture] = useState(null);
  const [error, setError] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searchError, setSearchError] = useState("");
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [theme, setTheme] = useState(
    () => window.localStorage.getItem("lecture2learn-theme") || "pastel",
  );

  useEffect(() => {
    window.localStorage.setItem("lecture2learn-theme", theme);
  }, [theme]);

  useEffect(() => {
    const query = searchTerm.trim().toLocaleLowerCase();
    if (query.length < 2) return undefined;

    let cancelled = false;
    const timeoutId = window.setTimeout(() => {
      setSearchLoading(true);
      setSearchError("");
      api.get("/api/lectures/")
        .then((response) => {
          if (cancelled) return;
          setSearchResults(response.data.filter((lecture) => (
            `${lecture.title} ${lecture.filename}`.toLocaleLowerCase().includes(query)
          )));
        })
        .catch((requestError) => {
          if (cancelled) return;
          setSearchError(
            requestError.response?.data?.detail ||
            "Could not search saved lectures.",
          );
        })
        .finally(() => {
          if (!cancelled) setSearchLoading(false);
        });
    }, 250);

    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
    };
  }, [searchTerm]);

  const handleUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setError("");
    setSelectedLecture(null);
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please select a PDF file.");
      event.target.value = "";
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setError("PDF must be smaller than 10 MB.");
      event.target.value = "";
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      setLoading(true);
      const response = await api.post("/api/lectures/upload", formData, {
        timeout: 180_000,
      });
      setSelectedLecture(response.data);
      setActiveSection("lecture");
    } catch (requestError) {
      if (["ECONNABORTED", "ETIMEDOUT"].includes(requestError.code)) {
        setError(
          "Upload timed out after 3 minutes. Check My Lectures before retrying; "
          + "the server may still finish processing."
        );
      } else {
        setError(
          requestError.response?.data?.detail ||
          "Something went wrong while processing your PDF."
        );
      }
    } finally {
      setLoading(false);
      event.target.value = "";
    }
  };

  const activeLabel = navigation.find((item) => item.id === activeSection)?.label
    || (activeSection === "settings" ? "Settings" : "Lecture details");

  const openLecture = (lecture) => {
    setSelectedLecture(lecture);
    setSearchTerm("");
    setSearchOpen(false);
    setActiveSection("lecture");
  };

  return (
    <div className="app-container" data-theme={theme}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <BookOpen className="brand-book" size={39} />
            <GraduationCap className="brand-cap" size={38} />
          </div>
          <div className="brand-copy">
            <h2>Lecture2Learn</h2>
            <small>Learn smarter. Grow faster.</small>
          </div>
        </div>

        <p className="nav-label">MENU</p>
        <nav aria-label="Main navigation">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-item${activeSection === id ? " active" : ""}`}
              onClick={() => setActiveSection(id)}
              aria-current={activeSection === id ? "page" : undefined}
            >
              <Icon size={19} /> {label}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="profile">
            <div className="avatar">L</div>
            <div>
              <strong>Local learner</strong>
              <small>Personal learning profile</small>
            </div>
          </div>
          <button
            className={`nav-item sidebar-settings${activeSection === "settings" ? " active" : ""}`}
            onClick={() => setActiveSection("settings")}
            aria-current={activeSection === "settings" ? "page" : undefined}
          >
            <Settings size={19} /> Settings
          </button>
        </div>
      </aside>

      <main className="main-content">
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          hidden
          onChange={handleUpload}
        />

        <header className={`topbar${activeSection === "dashboard" ? " dashboard-topbar" : ""}`}>
          <div>
            <p className="welcome-label">YOUR LEARNING SPACE</p>
            <h2>{activeLabel}</h2>
          </div>
          <div className="topbar-search-wrap">
            <label className="topbar-search" htmlFor="lecture-search">
              <Search size={18} />
              <input
                id="lecture-search"
                type="search"
                placeholder="Search lectures and files..."
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
                onFocus={() => setSearchOpen(true)}
                onBlur={() => window.setTimeout(() => setSearchOpen(false), 140)}
                aria-expanded={searchOpen && Boolean(searchTerm.trim())}
                aria-controls="lecture-search-results"
              />
              {searchTerm && (
                <button
                  className="search-clear"
                  type="button"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    setSearchTerm("");
                    setSearchResults([]);
                  }}
                  aria-label="Clear search"
                >
                  <X size={15} />
                </button>
              )}
            </label>
            {searchOpen && searchTerm.trim() && (
              <div className="search-results" id="lecture-search-results">
                {searchTerm.trim().length < 2 ? (
                  <p>Type at least two characters to search.</p>
                ) : searchLoading ? (
                  <p><LoaderCircle className="spin" size={15} /> Searching saved lectures...</p>
                ) : searchError ? (
                  <p role="alert">{searchError}</p>
                ) : searchResults.length ? (
                  searchResults.slice(0, 6).map((lecture) => (
                    <button
                      key={lecture.id}
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => openLecture(lecture)}
                    >
                      <BookOpen size={17} />
                      <span>
                        <strong>{lecture.title}</strong>
                        <small>{lecture.filename}</small>
                      </span>
                    </button>
                  ))
                ) : (
                  <p>No saved lectures match that search.</p>
                )}
              </div>
            )}
          </div>
          <div className="top-actions">
            {activeSection === "dashboard" && (
              <button
                className="theme-toggle"
                onClick={() => setTheme((current) => current === "pastel" ? "sunshine" : "pastel")}
                aria-label={`Switch to ${theme === "pastel" ? "warm pastel" : "pastel clay"} theme`}
                title={`Switch to ${theme === "pastel" ? "warm pastel" : "pastel clay"} theme`}
              >
                <Sun size={20} />
              </button>
            )}
            <div className="avatar">L</div>
          </div>
        </header>

        {error && <p className="result-error global-upload-error" role="alert">{error}</p>}

        {activeSection === "dashboard" && (
          <DashboardSection
            onUpload={() => !loading && fileInputRef.current?.click()}
            onNavigate={setActiveSection}
            onOpenLecture={openLecture}
            uploading={loading}
          />
        )}

        {activeSection === "lectures" && (
          <LecturesSection
            onOpenLecture={openLecture}
            onUpload={() => !loading && fileInputRef.current?.click()}
          />
        )}
        {activeSection === "lecture" && (
          <LectureDetails
            key={selectedLecture?.id || "empty-lecture"}
            lecture={selectedLecture}
            onBack={() => setActiveSection("lectures")}
            onOpenFlashcards={() => setActiveSection("flashcards")}
            onOpenQuizzes={() => setActiveSection("quizzes")}
          />
        )}
        {activeSection === "flashcards" && (
          <FlashcardsSection initialLecture={selectedLecture} />
        )}
        {activeSection === "quizzes" && (
          <QuizSection initialLecture={selectedLecture} />
        )}
        {activeSection === "analytics" && <AnalyticsSection />}
        {activeSection === "memory" && (
          <MemorySection onOpenSettings={() => setActiveSection("settings")} />
        )}
        {activeSection === "revision" && <RevisionSection />}
        {activeSection === "settings" && (
          <SettingsSection
            theme={theme}
            onThemeChange={setTheme}
            onOpenMemory={() => setActiveSection("memory")}
          />
        )}
        {activeSection === "youtube" && (
          <YouTubeSection
            onProcessed={(lecture) => {
              setSelectedLecture(lecture);
              setActiveSection("lecture");
            }}
          />
        )}

        <footer>
          Made for curious minds. Powered by AI. <Sparkles size={14} />
        </footer>
      </main>
    </div>
  );
}

export default App;
