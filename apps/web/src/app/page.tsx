"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  DEFAULT_RENDER_OPTIONS,
  type AgentTraceEntry,
  type LectureJob,
  type LectureOutputMode,
  type Material,
  type RenderOptions,
  type SlideDeckSpec,
  type SubjectPackInfo,
  type User,
} from "@lecture/design-system";
import {
  API_BASE,
  createLecture,
  deleteCustomPack,
  getLecture,
  getMe,
  listLectures,
  listSubjectPacks,
  login,
  updateDeckAndRerender,
  uploadMaterial,
} from "@/lib/api";
import { TopBar } from "@/features/top-bar/TopBar";
import { LoginView } from "@/features/auth/LoginView";
import {
  CreateLectureForm,
  type CreateLectureValues,
} from "@/features/create-lecture/CreateLectureForm";
import { PackBuilderModal } from "@/features/subject-packs/PackBuilderModal";
import { JobProgressPanel } from "@/features/job-progress/JobProgressPanel";
import { SlideStudio } from "@/features/slide-studio/SlideStudio";
import { Badge, Card, CardContent } from "@/ui";

export default function HomePage() {
  const [token, setToken] = useState<string>("");
  const [user, setUser] = useState<User | null>(null);
  const [authError, setAuthError] = useState("");

  const [packs, setPacks] = useState<SubjectPackInfo[]>([]);
  const [selectedPackId, setSelectedPackId] = useState("general");
  const [packModalOpen, setPackModalOpen] = useState(false);
  const [editingPack, setEditingPack] = useState<SubjectPackInfo | null>(null);
  // TODO(PR-FE-09): Chuyển danh sách lịch sử sang LectureHistoryList.
  const [recentJobs, setRecentJobs] = useState<LectureJob[]>([]);

  const [outputMode, setOutputMode] = useState<LectureOutputMode>("video");
  const [voice, setVoice] = useState("vi-female-1");
  const [renderOptions, setRenderOptions] = useState<RenderOptions>(
    structuredClone(DEFAULT_RENDER_OPTIONS)
  );

  const [material, setMaterial] = useState<Material | null>(null);
  const [job, setJob] = useState<LectureJob | null>(null);
  const [editableDeck, setEditableDeck] = useState<SlideDeckSpec | null>(null);
  const [streamedPlan, setStreamedPlan] = useState("");
  const [agentEvents, setAgentEvents] = useState<AgentTraceEntry[]>([]);
  const [statusMessage, setStatusMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    // TODO(PR-FE-01): Đọc và kiểm tra cả refresh_token khi mở lại trang.
    const saved = localStorage.getItem("access_token");
    if (saved) {
      setToken(saved);
      listSubjectPacks(saved).then(setPacks).catch(() => {});
      getMe(saved)
        .then((me) => {
          setUser(me);
          refreshHistory(saved);
        })
        .catch(() => {
          localStorage.removeItem("access_token");
          setToken("");
          listSubjectPacks().then(setPacks).catch(() => {});
        });
    } else {
      listSubjectPacks().then(setPacks).catch(() => {});
    }
    return () => {
      eventSourceRef.current?.close();
    };
  }, []);

  function refreshHistory(accessToken: string) {
    listLectures(accessToken)
      .then(setRecentJobs)
      .catch(() => {});
  }

  function selectJob(selected: LectureJob) {
    setJob(selected);
    setStreamedPlan(selected.lesson_plan_md || "");
    setAgentEvents(selected.agent_trace || []);
    setOutputMode(selected.output_mode);
    setVoice(selected.voice);
    if (selected.render_options) {
      setRenderOptions(structuredClone(selected.render_options));
    }
    setEditableDeck(selected.deck_json ? structuredClone(selected.deck_json) : null);
  }

  // TODO(PR-FE-11): Nghe tiến độ theo ID bài giảng cho mọi loại lần chạy, gồm snapshot và
  //   cancelled.
  function watchJobEvents(jobId: string, accessToken: string) {
    eventSourceRef.current?.close();
    const sseUrl = `${API_BASE}/api/v1/lectures/${jobId}/stream?token=${encodeURIComponent(accessToken)}`;
    const es = new EventSource(sseUrl);
    eventSourceRef.current = es;

    es.addEventListener("plan_chunk", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setStreamedPlan((prev) => prev + (data.delta || ""));
    });

    es.addEventListener("agent_event", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data) as AgentTraceEntry;
      setAgentEvents((prev) => [...prev, data]);
    });

    es.addEventListener("progress", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setStatusMessage(data.message || data.status);
      setJob((prev) =>
        prev ? { ...prev, status: data.status, progress: data.progress } : prev
      );
    });

    es.addEventListener("completed", async () => {
      es.close();
      const finalJob = await getLecture(accessToken, jobId);
      selectJob(finalJob);
      setStatusMessage("Đã hoàn tất bài giảng.");
      setBusy(false);
      getMe(accessToken).then(setUser).catch(() => {});
      refreshHistory(accessToken);
    });

    es.addEventListener("failed", (ev) => {
      es.close();
      const data = JSON.parse((ev as MessageEvent).data);
      setError(data.error || "Không thể hoàn tất bài giảng. Credit đã được hoàn lại.");
      setBusy(false);
      getMe(accessToken).then(setUser).catch(() => {});
      refreshHistory(accessToken);
    });

    // TODO(PR-FE-02): Đóng kết nối, hỏi lại trạng thái job; còn chạy thì nối lại sau 2s, 4s, 8s
    //   (tối đa 4 lần) và nhớ hủy hẹn giờ nối lại khi đổi bài hoặc rời trang.
    es.onerror = () => {
      es.close();
      setBusy(false);
    };
  }

  async function handleLogin(email: string, password: string) {
    setAuthError("");
    try {
      const res = await login(email, password);
      // TODO(PR-FE-01): Lưu thêm res.refresh_token.
      localStorage.setItem("access_token", res.access_token);
      setToken(res.access_token);
      const me = await getMe(res.access_token);
      setUser(me);
      listSubjectPacks(res.access_token).then(setPacks).catch(() => {});
      refreshHistory(res.access_token);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Đăng nhập thất bại");
    }
  }

  // TODO(PR-FE-01): Xóa cả refresh_token khi đăng xuất.
  function handleLogout() {
    eventSourceRef.current?.close();
    localStorage.removeItem("access_token");
    setToken("");
    setUser(null);
    setJob(null);
    setEditableDeck(null);
    setRecentJobs([]);
    setSelectedPackId("general");
    listSubjectPacks().then(setPacks).catch(() => {});
  }

  function handleOpenPackBuilder(packToEdit?: SubjectPackInfo | null) {
    setEditingPack(packToEdit || null);
    setPackModalOpen(true);
  }

  function handlePackSaved(saved: SubjectPackInfo) {
    setPacks((prev) => {
      const exists = prev.some((p) => p.id === saved.id);
      if (exists) {
        return prev.map((p) => (p.id === saved.id ? saved : p));
      }
      return [...prev, saved];
    });
    setSelectedPackId(saved.id);
  }

  async function handleDeleteCustomPack(pack: SubjectPackInfo) {
    if (!token) return;
    setError("");
    try {
      await deleteCustomPack(token, pack.id);
      setPacks((prev) => prev.filter((p) => p.id !== pack.id));
      if (selectedPackId === pack.id) {
        setSelectedPackId("general");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể xóa gói môn học");
    }
  }

  // TODO(PR-FE-10): Đổi thành tạo bài nháp rồi sang bước dàn ý; không trừ credit ở đây.
  // TODO(PR-FE-03): Nếu chọn học liệu cũ thì bỏ bước upload, truyền thẳng material_id.
  async function handleCreateLecture(values: CreateLectureValues) {
    if (!token) return;
    setError("");
    setBusy(true);
    setStreamedPlan("");
    setAgentEvents([]);
    setEditableDeck(null);
    setStatusMessage("Đang đọc tài liệu và tách mục lục...");

    try {
      const uploaded = await uploadMaterial(token, values.file);
      setMaterial(uploaded);

      setStatusMessage("Đang bắt đầu soạn bài giảng...");
      const created = await createLecture(token, {
        material_id: uploaded.id,
        title: values.title.trim() || undefined,
        subject_pack: values.subjectPack,
        output_mode: values.outputMode,
        include_images: values.includeImages,
        voice: values.voice,
        render_options: values.renderOptions,
      });
      setJob(created);
      getMe(token).then(setUser).catch(() => {});
      watchJobEvents(created.id, token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã xảy ra lỗi");
      setBusy(false);
    }
  }

  // TODO(PR-FE-12): Bỏ luồng lưu kèm xuất lại; slide tự lưu trong SlideStudio.
  async function handleRerender() {
    if (!token || !job || !editableDeck) return;
    setError("");
    setBusy(true);
    setStatusMessage("Đang lưu thay đổi và xuất lại Slide / Video...");
    try {
      const updated = await updateDeckAndRerender(token, job.id, {
        deck: editableDeck,
        output_mode: outputMode,
        voice,
        render_options: renderOptions,
      });
      setJob(updated);
      getMe(token).then(setUser).catch(() => {});
      watchJobEvents(updated.id, token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể cập nhật lại bản xuất");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <TopBar user={user} onLogout={handleLogout} />

      {!user ? (
        <LoginView onSubmit={handleLogin} error={authError} />
      ) : (
        <div className="space-y-6">
          {recentJobs.length > 0 && (
            <Card>
              <CardContent className="flex flex-wrap items-center gap-2 py-3.5">
                <span className="mr-1 text-xs font-medium text-fg-muted">
                  Đã tạo gần đây:
                </span>
                {recentJobs.slice(0, 6).map((item) => {
                  const active = job?.id === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      disabled={busy}
                      onClick={() => selectJob(item)}
                      className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs transition-all disabled:opacity-50 ${
                        active
                          ? "border-brand bg-brand-subtle font-semibold text-fg"
                          : "border-border bg-canvas-subtle text-fg-secondary hover:border-border-strong"
                      }`}
                    >
                      <span className="max-w-[180px] truncate">{item.title}</span>
                      <Badge
                        variant={
                          item.status === "completed"
                            ? "success"
                            : item.status === "failed"
                              ? "danger"
                              : "brand"
                        }
                      >
                        {item.output_mode === "video" ? "Video" : "Slide"}
                      </Badge>
                    </button>
                  );
                })}
              </CardContent>
            </Card>
          )}

          <CreateLectureForm
            packs={packs}
            selectedPackId={selectedPackId}
            onSelectedPackIdChange={setSelectedPackId}
            onOpenPackBuilder={handleOpenPackBuilder}
            onDeleteCustomPack={handleDeleteCustomPack}
            outputMode={outputMode}
            onOutputModeChange={setOutputMode}
            voice={voice}
            onVoiceChange={setVoice}
            renderOptions={renderOptions}
            onRenderOptionsChange={setRenderOptions}
            busy={busy}
            error={error}
            onSubmit={handleCreateLecture}
          />

          <PackBuilderModal
            open={packModalOpen}
            token={token}
            isAdmin={user.role === "admin"}
            initialPack={editingPack}
            onClose={() => setPackModalOpen(false)}
            onSaved={handlePackSaved}
          />

          {(job || streamedPlan) && (
            <JobProgressPanel
              job={job}
              material={material}
              statusMessage={statusMessage}
              streamedPlan={streamedPlan}
              agentEvents={agentEvents}
            />
          )}

          {/* TODO(PR-FE-11): Thêm bước OutlineReview giữa form tạo bài và SlideStudio. */}
          {job?.status === "completed" && editableDeck && (
            <SlideStudio
              job={job}
              editableDeck={editableDeck}
              onDeckChange={setEditableDeck}
              outputMode={outputMode}
              renderOptions={renderOptions}
              onRenderOptionsChange={setRenderOptions}
              busy={busy}
              onRerender={handleRerender}
            />
          )}
        </div>
      )}
    </main>
  );
}
