
import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';

import {
  Play,
  Download,
  ChevronDown,
  FileText,
  Sparkles,
  Loader2,
  AlertCircle
} from 'lucide-react';

import { motion } from 'framer-motion';
import { AppLayout } from '../components/layout/AppLayout';
import { api } from '../services/api';

export const ExportReportPage = () => {
  const [searchParams] = useSearchParams();

  // Active video ID
  const [mediaId, setMediaId] = useState(
    searchParams.get('mediaId') ||
    localStorage.getItem('activeMediaId') ||
    ''
  );

  const [currentVideo, setCurrentVideo] = useState(null);
  const [flashcards, setFlashcards] = useState([]);
  const [quizList, setQuizList] = useState([]);

  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  // Export options
  const [contentOptions, setContentOptions] = useState({
    overview: true,
    keyPoints: true,
    chapters: true,
    notes: true,
    flashcards: false,
    quiz: false
  });

  const [fileFormat, setFileFormat] = useState('pdf');
  const [layoutStyle, setLayoutStyle] = useState('Clean and Modern');
  const [isDownloading, setIsDownloading] = useState(false);

  // --------------------------------------------------
  // HELPER FUNCTIONS
  // --------------------------------------------------

  const getMediaId = (item) => {
    return String(
      item?.id ??
      item?._id ??
      item?.mediaId ??
      item?.media_id ??
      item?.videoId ??
      item?.video_id ??
      ''
    );
  };

  const getText = (value) => {
    if (typeof value === 'string') return value;

    if (Array.isArray(value)) {
      return value
        .map(item =>
          typeof item === 'string'
            ? item
            : item?.text || item?.content || ''
        )
        .filter(Boolean)
        .join('\n');
    }

    if (value && typeof value === 'object') {
      return (
        value.text ||
        value.content ||
        value.summary ||
        ''
      );
    }

    return '';
  };

  const getChapters = (video) => {
    const chapters =
      video?.chapters ||
      video?.chapterData ||
      video?.chapter_data ||
      [];

    return Array.isArray(chapters) ? chapters : [];
  };

  const getKeyPoints = (video) => {
    const points =
      video?.keyTakeaways ||
      video?.key_takeaways ||
      video?.keyPoints ||
      video?.key_points ||
      video?.takeaways ||
      [];

    if (Array.isArray(points)) return points;

    return points ? [points] : [];
  };

  const getChapterTitle = (chapter) => {
    return chapter?.title || chapter?.name || 'Untitled chapter';
  };

  const getChapterTime = (chapter) => {
    return (
      chapter?.time ||
      chapter?.timestamp ||
      chapter?.startTime ||
      chapter?.start_time ||
      chapter?.start ||
      ''
    );
  };

  const getChapterSummary = (chapter) => {
    return (
      chapter?.summary ||
      chapter?.description ||
      chapter?.content ||
      ''
    );
  };

  // --------------------------------------------------
  // LOAD ACTIVE VIDEO USING EXACT MEDIA ID
  // --------------------------------------------------

  const loadActiveVideo = useCallback(async (id) => {
    if (!id) {
      setCurrentVideo(null);
      setFlashcards([]);
      setQuizList([]);
      setLoadError(
        'Please ingest a video before exporting a report.'
      );
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setLoadError('');

    try {
      console.log(
        '[ExportReportPage] Loading exact media ID:',
        id
      );

      // Fetch ONLY the selected video.
      const selectedVideo = await api.getMediaById(id);

      if (!selectedVideo) {
        throw new Error('Selected video was not found.');
      }

      const returnedId = getMediaId(selectedVideo);

      if (returnedId !== String(id)) {
        throw new Error(
          'The returned video ID does not match the selected video.'
        );
      }

      setCurrentVideo(selectedVideo);

      console.log(
        '[ExportReportPage] Loaded selected video:',
        selectedVideo.title,
        'ID:',
        returnedId
      );

      // Fetch flashcards and quiz for the SAME video.
      try {
        const quizResponse = await api.getQuiz(id);
        const quizData = quizResponse?.data ?? quizResponse;

        setFlashcards(
          Array.isArray(quizData?.flashcards)
            ? quizData.flashcards
            : []
        );

        setQuizList(
          Array.isArray(quizData?.quiz)
            ? quizData.quiz
            : Array.isArray(quizData?.questions)
              ? quizData.questions
              : []
        );

      } catch (quizError) {
        console.warn(
          '[ExportReportPage] Could not load quiz data for media ID:',
          id,
          quizError
        );

        setFlashcards([]);
        setQuizList([]);
      }

    } catch (error) {
      console.error(
        '[ExportReportPage] Loading error:',
        error
      );

      setCurrentVideo(null);
      setFlashcards([]);
      setQuizList([]);

      setLoadError(
        error.message || 'Unable to load the selected video.'
      );

    } finally {
      setIsLoading(false);
    }
  }, []);

  // --------------------------------------------------
  // SYNCHRONIZE ACTIVE VIDEO
  // --------------------------------------------------

  useEffect(() => {
    const syncActiveVideo = () => {
      const urlId = new URLSearchParams(
        window.location.search
      ).get('mediaId');

      const storedId = localStorage.getItem('activeMediaId');

      const newId = urlId || storedId || '';

      if (urlId) {
        localStorage.setItem('activeMediaId', urlId);
      }

      setMediaId(previous =>
        previous === newId ? previous : newId
      );
    };

    syncActiveVideo();

    window.addEventListener(
      'activeMediaChanged',
      syncActiveVideo
    );

    window.addEventListener('storage', syncActiveVideo);
    window.addEventListener('popstate', syncActiveVideo);

    return () => {
      window.removeEventListener(
        'activeMediaChanged',
        syncActiveVideo
      );

      window.removeEventListener(
        'storage',
        syncActiveVideo
      );

      window.removeEventListener(
        'popstate',
        syncActiveVideo
      );
    };
  }, []);

  useEffect(() => {
    const urlId = searchParams.get('mediaId');

    if (urlId) {
      localStorage.setItem('activeMediaId', urlId);
      setMediaId(urlId);
    }
  }, [searchParams]);

  // Load whenever the active video ID changes.
  useEffect(() => {
    loadActiveVideo(mediaId);
  }, [mediaId, loadActiveVideo]);

  // --------------------------------------------------
  // CONTENT OPTIONS
  // --------------------------------------------------

  const toggleOption = (key) => {
    setContentOptions(previous => ({
      ...previous,
      [key]: !previous[key]
    }));
  };

  // --------------------------------------------------
  // GET DISPLAY DATA
  // --------------------------------------------------

  const summary = getText(
    currentVideo?.summary ||
    currentVideo?.overview ||
    currentVideo?.summaryOverview ||
    currentVideo?.summary_overview
  );

  const keyPoints = currentVideo
    ? getKeyPoints(currentVideo)
    : [];

  const chapters = currentVideo
    ? getChapters(currentVideo)
    : [];

  const notes = getText(
    currentVideo?.notes ||
    currentVideo?.studyNotes ||
    currentVideo?.study_notes
  );

  const actionItems = getText(
    currentVideo?.actionItems ||
    currentVideo?.action_items
  );

  const transcript = getText(currentVideo?.transcript);

  const title =
    currentVideo?.title ||
    currentVideo?.filename ||
    currentVideo?.fileName ||
    'Untitled Video';

  const date =
    currentVideo?.date ||
    currentVideo?.createdAt ||
    currentVideo?.created_at ||
    '';

  const thumbnail =
    currentVideo?.thumbnail ||
    currentVideo?.thumbnailUrl ||
    currentVideo?.thumbnail_url ||
    '';

  // --------------------------------------------------
  // BUILD REPORT CONTENT
  // --------------------------------------------------

  const buildReport = () => {
    let report = `AI VIDEO SUMMARIZER - STUDY DIGEST\n`;
    report += `====================================\n\n`;

    report += `VIDEO TITLE: ${title}\n`;
    report += `DATE: ${date}\n\n`;

    if (contentOptions.overview) {
      report += `SUMMARY OVERVIEW\n`;
      report += `----------------\n`;
      report += `${summary || 'No summary available.'}\n\n`;
    }

    if (contentOptions.keyPoints) {
      report += `KEY TAKEAWAYS\n`;
      report += `-------------\n`;

      report += keyPoints.length
        ? keyPoints.map((point, index) =>
            `${index + 1}. ${getText(point)}`
          ).join('\n')
        : 'No key points available.';

      report += '\n\n';
    }

    if (contentOptions.chapters) {
      report += `CHAPTERS AND TIMESTAMPS\n`;
      report += `-----------------------\n`;

      report += chapters.length
        ? chapters.map((chapter, index) =>
            `${index + 1}. [${getChapterTime(chapter)}] ${getChapterTitle(chapter)}\n${getChapterSummary(chapter)}`
          ).join('\n\n')
        : 'No chapters available.';

      report += '\n\n';
    }

    if (contentOptions.notes) {
      report += `NOTES\n`;
      report += `-----\n`;
      report += `${notes || 'No notes available.'}\n\n`;
    }

    if (contentOptions.flashcards) {
      report += `FLASHCARDS\n`;
      report += `----------\n`;

      report += flashcards.length
        ? flashcards.map((card, index) =>
            `${index + 1}. Question: ${card.question || ''}\nAnswer: ${card.answer || ''}`
          ).join('\n\n')
        : 'No flashcards available.';

      report += '\n\n';
    }

    if (contentOptions.quiz) {
      report += `QUIZ QUESTIONS\n`;
      report += `--------------\n`;

      report += quizList.length
        ? quizList.map((question, index) =>
            `${index + 1}. ${question.question || ''}\n` +
            `${(question.options || []).map((option, optionIndex) =>
              `${String.fromCharCode(65 + optionIndex)}. ${
                typeof option === 'string'
                  ? option
                  : option?.text || option?.label || ''
              }`
            ).join('\n')}`
          ).join('\n\n')
        : 'No quiz questions available.';

      report += '\n\n';
    }

    if (actionItems) {
      report += `ACTION ITEMS\n`;
      report += `------------\n`;
      report += `${actionItems}\n\n`;
    }

    if (contentOptions.notes && transcript) {
      report += `FULL TRANSCRIPT\n`;
      report += `---------------\n`;
      report += `${transcript}\n\n`;
    }

    return report;
  };

  // --------------------------------------------------
  // DOWNLOAD REPORT
  // --------------------------------------------------

  const handleDownload = () => {
    if (!currentVideo) return;

    setIsDownloading(true);

    try {
      if (fileFormat === 'pdf') {
        window.print();
        setIsDownloading(false);
        return;
      }

      const textContent = buildReport();

      const blob = new Blob(
        [textContent],
        {
          type: 'text/plain;charset=utf-8'
        }
      );

      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');

      link.href = url;

      const safeTitle = title.replace(
        /[^a-z0-9]/gi,
        '_'
      );

      link.download =
        `${safeTitle}_summary.${fileFormat === 'docx' ? 'doc' : 'txt'}`;

      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      URL.revokeObjectURL(url);

    } catch (error) {
      console.error(
        '[ExportReportPage] Download error:',
        error
      );

      alert(
        'Unable to export the report. Please try again.'
      );

    } finally {
      setIsDownloading(false);
    }
  };

  // --------------------------------------------------
  // LOADING UI
  // --------------------------------------------------

  if (isLoading) {
    return (
      <AppLayout>
        <div className="min-h-[60vh] flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 animate-spin text-[var(--color-primary)]" />

          <p className="text-sm text-[var(--color-text-body)]">
            Loading report for your selected video...
          </p>
        </div>
      </AppLayout>
    );
  }

  // --------------------------------------------------
  // ERROR UI
  // --------------------------------------------------

  if (loadError || !currentVideo) {
    return (
      <AppLayout>
        <div className="max-w-3xl mx-auto mt-12 glass-card p-8 text-center space-y-4">

          <AlertCircle className="w-10 h-10 mx-auto text-[var(--color-primary)]" />

          <h2 className="text-xl font-bold text-[var(--color-text)]">
            Unable to load report
          </h2>

          <p className="text-sm text-[var(--color-text-body)]">
            {loadError || 'Please ingest a video first.'}
          </p>

        </div>
      </AppLayout>
    );
  }

  // --------------------------------------------------
  // MAIN PAGE
  // --------------------------------------------------

  return (
    <AppLayout>
      <div className="space-y-6 animate-fade-in">

        {/* HEADER */}

        <div>
          <h1 className="text-3xl font-extrabold text-[var(--color-text)] tracking-tight">
            Export Report
          </h1>

          <p className="text-sm text-[var(--color-text-body)] mt-1">
            Download a clean, well-formatted summary of your lecture.
          </p>
        </div>

        {/* THREE COLUMN LAYOUT */}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">

          {/* COLUMN 1: CONTENT CHECKLIST */}

          <div className="lg:col-span-3 glass-card p-5 space-y-4">

            <h2 className="text-sm font-bold text-[var(--color-text)] border-b border-[var(--color-border)] pb-3 flex items-center gap-2">
              <FileText className="w-4 h-4 text-[var(--color-secondary)]" />
              Summary Content
            </h2>

            <div className="space-y-3 text-sm">

              {[
                { key: 'overview', label: 'Summary Overview' },
                { key: 'keyPoints', label: 'Key Points' },
                { key: 'chapters', label: 'Chapters & Timestamps' },
                { key: 'notes', label: 'Notes' },
                { key: 'flashcards', label: 'Flashcards' },
                { key: 'quiz', label: 'Quiz Questions' }
              ].map(item => (
                <label
                  key={item.key}
                  className="flex items-center gap-3 cursor-pointer group"
                >

                  <input
                    type="checkbox"
                    checked={contentOptions[item.key]}
                    onChange={() => toggleOption(item.key)}
                    className="w-4 h-4 rounded accent-[var(--color-primary)] cursor-pointer"
                  />

                  <span className="font-medium text-[var(--color-text-body)] group-hover:text-[var(--color-primary)] transition-colors">
                    {item.label}
                  </span>

                </label>
              ))}

            </div>
          </div>

          {/* COLUMN 2: LIVE PREVIEW */}

          <div className="lg:col-span-6 glass-card p-4 sm:p-6 flex flex-col items-center">

            <span className="text-xs font-bold text-[var(--color-text-muted)] self-start mb-3 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-[var(--color-primary)]" />
              Live Preview
            </span>

            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="w-full bg-white text-slate-900 rounded-xl shadow-xl p-6 sm:p-8 space-y-4 text-xs font-sans border border-slate-200"
            >

              {/* DOCUMENT HEADER */}

              <div className="flex items-center justify-between border-b border-slate-200 pb-3">

                <div className="flex items-center gap-2">

                  <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-[#FF6B6B] to-[#4FACFE] flex items-center justify-center text-white shadow-sm">
                    <Play className="w-3 h-3 fill-white ml-0.5" />
                  </div>

                  <span className="font-extrabold text-slate-900 text-sm">
                    AI Video Summarizer
                  </span>

                </div>

                <span className="text-[10px] text-slate-400 font-bold tracking-wider">
                  STUDENT STUDY DIGEST
                </span>

              </div>

              {/* VIDEO TITLE */}

              <div className="flex items-start justify-between gap-4">

                <div>
                  <h3 className="text-lg font-bold text-slate-900 leading-tight">
                    {title}
                  </h3>

                  <p className="text-[11px] font-medium text-slate-500 mt-1">
                    {date}
                  </p>
                </div>

                {thumbnail && (
                  <div className="w-28 aspect-video rounded-lg overflow-hidden bg-slate-100 shrink-0 border border-slate-200 shadow-sm">

                    <img
                      src={thumbnail}
                      alt={title}
                      className="w-full h-full object-cover"
                    />

                  </div>
                )}

              </div>

              {/* SUMMARY OVERVIEW */}

              {contentOptions.overview && (
                <div className="space-y-1.5 pt-3">

                  <h4 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider border-b border-slate-100 pb-1">
                    Summary Overview
                  </h4>

                  <div className="text-slate-600 leading-relaxed text-[11px] whitespace-pre-wrap">
                    {summary || 'No summary available for this video.'}
                  </div>

                </div>
              )}

              {/* KEY TAKEAWAYS */}

              {contentOptions.keyPoints && (
                <div className="space-y-1 pt-3">

                  <h4 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider border-b border-slate-100 pb-1">
                    Key Takeaways
                  </h4>

                  {keyPoints.length > 0 ? (
                    <ul className="list-disc pl-4 text-slate-600 space-y-1 text-[11px]">

                      {keyPoints.map((point, index) => (
                        <li key={index}>
                          {getText(point)}
                        </li>
                      ))}

                    </ul>
                  ) : (
                    <p className="text-slate-500">
                      No key takeaways available.
                    </p>
                  )}

                </div>
              )}

              {/* CHAPTERS */}

              {contentOptions.chapters && (
                <div className="space-y-1 pt-3">

                  <h4 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider border-b border-slate-100 pb-1">
                    Chapters & Timestamps
                  </h4>

                  <div className="space-y-2 text-[11px] text-slate-600">

                    {chapters.length > 0 ? (
                      chapters.map((chapter, index) => (
                        <div
                          key={chapter.id || index}
                          className="space-y-1"
                        >

                          <div className="flex justify-between items-center gap-2">

                            <span className="font-medium">
                              {index + 1}. {getChapterTitle(chapter)}
                            </span>

                            <span className="font-mono text-[10px] bg-slate-100 px-1.5 py-0.5 rounded text-slate-500 shrink-0">
                              {getChapterTime(chapter)}
                            </span>

                          </div>

                          {getChapterSummary(chapter) && (
                            <p className="text-slate-500">
                              {getChapterSummary(chapter)}
                            </p>
                          )}

                        </div>
                      ))
                    ) : (
                      <p>No chapters available.</p>
                    )}

                  </div>
                </div>
              )}

              {/* NOTES */}

              {contentOptions.notes && (
                <div className="space-y-1 pt-3">

                  <h4 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider border-b border-slate-100 pb-1">
                    Notes
                  </h4>

                  <p className="text-slate-600 text-[11px] leading-relaxed whitespace-pre-wrap">
                    {notes || 'No notes available.'}
                  </p>

                </div>
              )}

              {/* FLASHCARDS */}

              {contentOptions.flashcards && (
                <div className="space-y-2 pt-3">

                  <h4 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider border-b border-slate-100 pb-1">
                    Flashcards
                  </h4>

                  {flashcards.length > 0 ? (
                    flashcards.map((card, index) => (
                      <div key={index} className="text-slate-600">
                        <p className="font-semibold">
                          Q{index + 1}: {card.question}
                        </p>
                        <p>A: {card.answer}</p>
                      </div>
                    ))
                  ) : (
                    <p>No flashcards available.</p>
                  )}

                </div>
              )}

              {/* QUIZ */}

              {contentOptions.quiz && (
                <div className="space-y-2 pt-3">

                  <h4 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider border-b border-slate-100 pb-1">
                    Quiz Questions
                  </h4>

                  {quizList.length > 0 ? (
                    quizList.map((question, index) => (
                      <div
                        key={index}
                        className="text-slate-600 space-y-1"
                      >

                        <p className="font-semibold">
                          {index + 1}. {question.question}
                        </p>

                        {(question.options || []).map((option, optionIndex) => (
                          <p key={optionIndex}>
                            {String.fromCharCode(65 + optionIndex)}. {
                              typeof option === 'string'
                                ? option
                                : option?.text || option?.label || ''
                            }
                          </p>
                        ))}

                      </div>
                    ))
                  ) : (
                    <p>No quiz questions available.</p>
                  )}

                </div>
              )}

            </motion.div>
          </div>

          {/* COLUMN 3: EXPORT OPTIONS */}

          <div className="lg:col-span-3 glass-card p-5 space-y-5">

            <h2 className="text-sm font-bold text-[var(--color-text)] border-b border-[var(--color-border)] pb-3 flex items-center gap-2">
              <Download className="w-4 h-4 text-[var(--color-primary)]" />
              Export Options
            </h2>

            {/* FILE FORMAT */}

            <div className="space-y-2.5">

              <label className="block text-xs font-bold text-[var(--color-text)]">
                File Format
              </label>

              <div className="space-y-2 text-sm bg-white/50 p-3 rounded-xl border border-[var(--color-border)]">

                {['pdf', 'docx', 'txt'].map(fmt => (
                  <label
                    key={fmt}
                    className="flex items-center gap-2.5 cursor-pointer text-[var(--color-text-body)] hover:text-[var(--color-primary)] transition-colors"
                  >

                    <input
                      type="radio"
                      name="fileFormat"
                      value={fmt}
                      checked={fileFormat === fmt}
                      onChange={() => setFileFormat(fmt)}
                      className="w-4 h-4 accent-[var(--color-secondary)] cursor-pointer"
                    />

                    <span className="font-medium uppercase">
                      {fmt} {fmt === 'pdf' && '(Recommended)'}
                    </span>

                  </label>
                ))}

              </div>
            </div>

            {/* PAGE LAYOUT */}

            <div className="space-y-2">

              <label className="block text-xs font-bold text-[var(--color-text)]">
                Page Layout
              </label>

              <div className="relative">

                <select
                  value={layoutStyle}
                  onChange={(e) => setLayoutStyle(e.target.value)}
                  className="input-glass cursor-pointer appearance-none pr-8"
                >
                  <option value="Clean and Modern">
                    Clean and Modern
                  </option>

                  <option value="Academic Report">
                    Academic Report
                  </option>

                  <option value="Compact Outline">
                    Compact Outline
                  </option>
                </select>

                <ChevronDown className="w-4 h-4 text-[var(--color-text-muted)] absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />

              </div>
            </div>

            {/* DOWNLOAD BUTTON */}

            <div className="pt-4 border-t border-[var(--color-border)]">

              <button
                type="button"
                onClick={handleDownload}
                disabled={isDownloading}
                className="btn-primary w-full py-3 px-4 flex items-center justify-center gap-2 text-sm disabled:opacity-50"
              >

                {isDownloading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Download className="w-4 h-4" />
                )}

                <span>
                  Download {fileFormat.toUpperCase()}
                </span>

              </button>

            </div>

          </div>

        </div>
      </div>
    </AppLayout>
  );
};

export default ExportReportPage;
