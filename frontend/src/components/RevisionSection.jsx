import { useEffect, useState } from "react";
import {
  CalendarDays,
  Check,
  CheckCircle2,
  Clock3,
  LoaderCircle,
  RefreshCw,
  Rows3,
  Target,
} from "lucide-react";
import api from "../services/api";

function RevisionSection() {
  const [tasks, setTasks] = useState([]);
  const [filter, setFilter] = useState("upcoming");
  const [view, setView] = useState("list");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadTasks = () => api.get("/api/revision-plan")
    .then((response) => setTasks(response.data));

  useEffect(() => {
    loadTasks()
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load your revision plan."
        );
      })
      .finally(() => setLoading(false));
  }, []);

  const generatePlan = async () => {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post("/api/revision-plan/generate");
      setTasks(response.data);
      if (response.data.length === 0) {
        setNotice("Complete a quiz first; revision tasks are based on your actual topic scores.");
      }
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not generate your revision plan."
      );
    } finally {
      setLoading(false);
    }
  };

  const toggleTask = async (task) => {
    setError("");
    try {
      const response = await api.patch(`/api/revision-plan/${task.id}`, {
        completed: !task.completed,
      });
      setTasks((current) => current.map((item) => (
        item.id === task.id ? response.data : item
      )));
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not update this revision task."
      );
    }
  };

  const pendingTasks = tasks.filter((task) => !task.completed);
  const completedTasks = tasks.filter((task) => task.completed);
  const today = new Date();
  const dueTodayCount = pendingTasks.filter((task) => {
    const dueDate = new Date(task.due_date);
    return dueDate.toDateString() === today.toDateString();
  }).length;
  const pendingMinutes = pendingTasks.reduce(
    (total, task) => total + task.estimated_minutes,
    0,
  );
  const visibleTasks = tasks.filter((task) => (
    filter === "all"
    || (filter === "upcoming" && !task.completed)
    || (filter === "completed" && task.completed)
  ));
  const tasksByDate = visibleTasks.reduce((groups, task) => {
    const label = new Date(task.due_date).toLocaleDateString(undefined, {
      weekday: "long",
      month: "short",
      day: "numeric",
    });
    groups[label] = [...(groups[label] || []), task];
    return groups;
  }, {});
  const recommendation = pendingTasks[0];

  return (
    <section className="feature-view revision-page">
      <div className="section-heading">
        <div>
          <span className="eyebrow">A PLAN BUILT FROM YOUR LEARNING HISTORY</span>
          <h2>Your revision planner</h2>
          <p>Focus on topics recommended from recent quiz answers and learning memory.</p>
        </div>
        <button
          className="primary-button"
          onClick={generatePlan}
          disabled={loading}
        >
          {loading ? <LoaderCircle className="spin" size={16} /> : <RefreshCw size={16} />}
          Build my plan
        </button>
      </div>
      {error && <p className="result-error" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}
      {!loading && (
        <>
          <div className="revision-summary-grid">
            <article className="revision-summary-card summary-coral">
              <span><Target size={19} /></span><strong>{dueTodayCount}</strong><small>Due today</small>
            </article>
            <article className="revision-summary-card summary-peach">
              <span><Clock3 size={19} /></span><strong>{pendingMinutes}</strong><small>Minutes planned</small>
            </article>
            <article className="revision-summary-card summary-mint">
              <span><CheckCircle2 size={19} /></span><strong>{completedTasks.length}</strong><small>Completed tasks</small>
            </article>
          </div>
          {recommendation && (
            <aside className="revision-recommendation">
              <span className="recommendation-icon"><Target size={20} /></span>
              <div>
                <strong>Recommended next</strong>
                <p>{recommendation.activity}</p>
              </div>
              <span className="priority-pill">{recommendation.priority} priority</span>
            </aside>
          )}
          <div className="revision-toolbar">
            <div className="revision-filters" aria-label="Revision task filter">
              {[
                ["upcoming", `Upcoming (${pendingTasks.length})`],
                ["completed", `Completed (${completedTasks.length})`],
                ["all", `All tasks (${tasks.length})`],
              ].map(([value, label]) => (
                <button
                  className={filter === value ? "active" : ""}
                  key={value}
                  onClick={() => setFilter(value)}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="revision-view-switch" aria-label="Revision view">
              <button
                className={view === "list" ? "active" : ""}
                onClick={() => setView("list")}
                aria-label="List view"
              ><Rows3 size={17} /></button>
              <button
                className={view === "calendar" ? "active" : ""}
                onClick={() => setView("calendar")}
                aria-label="Schedule view"
              ><CalendarDays size={17} /></button>
            </div>
          </div>
        </>
      )}
      {loading && (
        <div className="empty-state">
          <LoaderCircle className="spin" />
          <p>Loading your revision tasks...</p>
        </div>
      )}
      {!loading && tasks.length === 0 && !notice && (
        <div className="empty-state">
          <CalendarDays size={30} />
          <h3>No revision tasks yet</h3>
          <p>Take a quiz, then build a plan based on the topics that need more practice.</p>
        </div>
      )}
      {!loading && tasks.length > 0 && visibleTasks.length === 0 && (
        <div className="empty-state">
          <CheckCircle2 size={28} />
          <h3>No tasks in this view</h3>
          <p>Switch filters to see the other items in your plan.</p>
        </div>
      )}
      {!loading && visibleTasks.length > 0 && (
        <div className={`revision-task-list${view === "calendar" ? " schedule-view" : ""}`}>
          {view === "calendar"
            ? Object.entries(tasksByDate).map(([date, dateTasks]) => (
              <section className="revision-date-group" key={date}>
                <h3><CalendarDays size={17} /> {date}</h3>
                {dateTasks.map((task) => (
                  <RevisionTask task={task} onToggle={toggleTask} key={task.id} />
                ))}
              </section>
            ))
            : visibleTasks.map((task) => (
              <RevisionTask task={task} onToggle={toggleTask} key={task.id} />
            ))}
        </div>
      )}
    </section>
  );
}

function RevisionTask({ task, onToggle }) {
  return (
    <article className={`revision-task-card priority-${task.priority}${task.completed ? " completed" : ""}`}>
      <button
        className="complete-task"
        onClick={() => onToggle(task)}
        aria-label={task.completed ? "Mark task incomplete" : "Mark task complete"}
      >
        {task.completed && <Check size={17} />}
      </button>
      <span className="revision-task-copy">
        <strong>{task.topic}</strong>
        <small>{task.activity}</small>
        <span className="revision-task-meta">
          <span className={`priority-pill priority-label-${task.priority}`}>{task.priority} priority</span>
          <span>{task.estimated_minutes} min</span>
          <span>Due {new Date(task.due_date).toLocaleDateString()}</span>
        </span>
      </span>
    </article>
  );
}

export default RevisionSection;
