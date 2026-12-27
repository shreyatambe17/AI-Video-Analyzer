
import React, { useState, useRef, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';

import {
  Plus,
  Bold,
  Italic,
  List,
  ListOrdered,
  Check,
  X,
  AlertCircle,
  Loader2
} from 'lucide-react';

import { motion, AnimatePresence } from 'framer-motion';
import { AppLayout } from '../components/layout/AppLayout';
import { api } from '../services/api';


export const SummaryNotesPage = () => {

  // --------------------------------------------------
  // VIDEO SELECTION
  // --------------------------------------------------

  const [searchParams] = useSearchParams();

  const [currentVideo, setCurrentVideo] = useState(null);

  const [isLoadingVideo, setIsLoadingVideo] = useState(true);

  const [videoError, setVideoError] = useState('');

  const textareaRef = useRef(null);


  // --------------------------------------------------
  // PAGE STATES
  // --------------------------------------------------

  const [activeTab, setActiveTab] = useState('chapters');

  const [selectedChapterId, setSelectedChapterId] = useState(null);

  const [noteText, setNoteText] = useState('');

  const [isSaved, setIsSaved] = useState(false);

  const [isSaving, setIsSaving] = useState(false);

  const [saveError, setSaveError] = useState('');


  // --------------------------------------------------
  // ADD NOTE MODAL STATES
  // --------------------------------------------------

  const [isAddModalOpen, setIsAddModalOpen] = useState(false);

  const [newNoteTitle, setNewNoteTitle] = useState('');

  const [newNoteChapterId, setNewNoteChapterId] = useState('');

  const [newNoteContent, setNewNoteContent] = useState('');

  const [newNoteError, setNewNoteError] = useState('');


  // --------------------------------------------------
  // LOAD SELECTED VIDEO
  // --------------------------------------------------

  useEffect(() => {

    let isActive = true;

    const loadSelectedVideo = async () => {

      setIsLoadingVideo(true);

      setVideoError('');

      setCurrentVideo(null);

      setNoteText('');

      setSelectedChapterId(null);

      setSaveError('');

      try {

        const requestedId =
          searchParams.get('mediaId') ||
          localStorage.getItem('activeMediaId');

        let video = null;

        if (requestedId) {

          // Load the exact selected video
          video = await api.getMediaById(requestedId);

          // Verify that the returned video matches the requested ID
          if (
            video &&
            String(video.id ?? video._id) !== String(requestedId)
          ) {
            throw new Error(
              'The selected video ID does not match the loaded video.'
            );
          }

        } else {

          // No selected ID: load the newest available video
          const items = await api.getMedia('', 'all', 'newest');

          video = items?.[0] || null;

        }

        if (!video) {

          throw new Error(
            'No video found. Please ingest a video first.'
          );

        }

        if (!isActive) return;

        setCurrentVideo(video);

        const videoId = video.id ?? video._id;

        if (videoId) {
          localStorage.setItem('activeMediaId', String(videoId));
        }

        setNoteText(video.notes || '');

        const videoChapters = Array.isArray(video.chapters)
          ? video.chapters
          : [];

        if (videoChapters.length > 0) {

          setSelectedChapterId(videoChapters[0].id);

          setNewNoteChapterId(videoChapters[0].id);

        } else {

          setSelectedChapterId(null);

          setNewNoteChapterId('');

        }

      } catch (error) {

        console.error('Load selected video error:', error);

        if (isActive) {

          setVideoError(
            error.message || 'Unable to load the selected video.'
          );

          setCurrentVideo(null);

        }

      } finally {

        if (isActive) {
          setIsLoadingVideo(false);
        }

      }

    };

    loadSelectedVideo();

    return () => {
      isActive = false;
    };

  }, [searchParams]);


  // --------------------------------------------------
  // CHAPTER DATA
  // --------------------------------------------------

  const chapters = Array.isArray(currentVideo?.chapters)
    ? currentVideo.chapters
    : [];

  const selectedChapter =
    chapters.find(
      chapter =>
        String(chapter.id) === String(selectedChapterId)
    ) || chapters[0] || null;


  // --------------------------------------------------
  // SAVE NOTES
  // --------------------------------------------------

  const handleSaveNote = async () => {

    if (!currentVideo) return;

    if (!noteText.trim()) {

      setSaveError('Note content cannot be empty.');

      return;

    }

    setSaveError('');

    setIsSaving(true);

    try {

      const videoId = currentVideo.id ?? currentVideo._id;

      await api.updateNotes(videoId, noteText);

      setCurrentVideo(previous => ({
        ...previous,
        notes: noteText
      }));

      setIsSaved(true);

      await api.addHistory({
        title: `Updated study notes for ${currentVideo.title}`,
        type: 'notes',
        color: 'amber'
      });

      setTimeout(() => {
        setIsSaved(false);
      }, 2000);

    } catch (error) {

      console.error('Save notes error:', error);

      setSaveError(
        error.message || 'Unable to save notes.'
      );

    } finally {

      setIsSaving(false);

    }

  };


  // --------------------------------------------------
  // TEXT FORMATTING
  // --------------------------------------------------

  const applyFormatting = (prefix, suffix = '') => {

    const textarea = textareaRef.current;

    if (!textarea) return;

    const start = textarea.selectionStart;

    const end = textarea.selectionEnd;

    const selectedText = noteText.substring(start, end);

    let replacement;

    if (prefix === '• ' || prefix === '1. ') {

      replacement = `${prefix}${selectedText || 'List item'}`;

    } else {

      replacement = `${prefix}${selectedText || 'formatted text'}${suffix}`;

    }

    const updated =
      noteText.substring(0, start) +
      replacement +
      noteText.substring(end);

    setNoteText(updated);

    setTimeout(() => {

      textarea.focus();

      textarea.setSelectionRange(
        start + prefix.length,
        start + replacement.length - suffix.length
      );

    }, 50);

  };


  // --------------------------------------------------
  // CREATE NEW NOTE
  // --------------------------------------------------

  const handleCreateNewNote = async (e) => {

    e.preventDefault();

    if (!currentVideo) return;

    if (!newNoteTitle.trim()) {

      setNewNoteError('Please provide a title for this note.');

      return;

    }

    if (!newNoteContent.trim()) {

      setNewNoteError('Please enter some note content.');

      return;

    }

    if (!chapters.some(
      chapter =>
        String(chapter.id) === String(newNoteChapterId)
    )) {

      setNewNoteError(
        'Please select a valid chapter for this note.'
      );

      return;

    }

    setNewNoteError('');

    const noteTitle = newNoteTitle.trim();

    const updatedContent =
      `${noteText.trim()}\n\n### ${noteTitle}\n\n${newNoteContent.trim()}`;

    setIsSaving(true);

    try {

      const videoId = currentVideo.id ?? currentVideo._id;

      await api.updateNotes(videoId, updatedContent);

      setNoteText(updatedContent);

      setCurrentVideo(previous => ({
        ...previous,
        notes: updatedContent
      }));

      setSelectedChapterId(newNoteChapterId);

      setIsSaved(true);

      setIsAddModalOpen(false);

      setNewNoteTitle('');

      setNewNoteContent('');

      await api.addHistory({
        title: `Added note: "${noteTitle}"`,
        type: 'notes',
        color: 'amber'
      });

      setTimeout(() => {
        setIsSaved(false);
      }, 2500);

    } catch (error) {

      console.error('Error saving note:', error);

      setNewNoteError(
        error.message || 'Unable to save the note.'
      );

    } finally {

      setIsSaving(false);

    }

  };


  // --------------------------------------------------
  // LOADING STATE
  // --------------------------------------------------

  if (isLoadingVideo) {

    return (
      <AppLayout>

        <div className="flex items-center justify-center min-h-[300px]">

          <div className="text-center">

            <Loader2 className="w-8 h-8 animate-spin mx-auto mb-3 text-[var(--color-primary)]" />

            <p className="text-sm font-semibold text-[var(--color-text-body)]">
              Loading video and chapters...
            </p>

          </div>

        </div>

      </AppLayout>
    );

  }


  // --------------------------------------------------
  // VIDEO ERROR STATE
  // --------------------------------------------------

  if (!currentVideo) {

    return (
      <AppLayout>

        <div className="glass-card p-6 m-4">

          <h2 className="font-bold text-lg text-[var(--color-text)]">
            Video unavailable
          </h2>

          <p className="text-sm mt-2 text-[var(--color-text-body)]">
            {videoError || 'Please ingest a video first.'}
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
            Notes & Chapters
          </h1>

          <p className="text-sm text-[var(--color-text-body)] mt-1">
            Key topics, timestamps and your personal notes.
          </p>

        </div>


        {/* VIDEO BANNER */}

        <div className="glass-card p-4 flex flex-col sm:flex-row sm:items-center gap-4">

          <div className="relative w-full sm:w-40 aspect-video rounded-xl overflow-hidden bg-slate-200 shrink-0 shadow-sm">

            {currentVideo.thumbnail && (

              <img
                src={currentVideo.thumbnail}
                alt={currentVideo.title}
                className="w-full h-full object-cover"
              />

            )}

            <div className="absolute bottom-2 right-2">

              <span className="bg-white/90 backdrop-blur-md text-[10px] font-bold text-[var(--color-text)] px-2 py-1 rounded-md shadow-sm">

                {currentVideo.duration || 'Duration unavailable'}

              </span>

            </div>

          </div>

          <div>

            <h2 className="text-lg font-bold text-[var(--color-text)]">
              {currentVideo.title}
            </h2>

            <p className="text-xs font-medium text-[var(--color-text-muted)] mt-1">
              {currentVideo.date || ''}
              {currentVideo.size ? ` • ${currentVideo.size}` : ''}
            </p>

          </div>

        </div>


        {/* MAIN LAYOUT */}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">


          {/* LEFT COLUMN */}

          <div className="lg:col-span-5 glass-card p-4 sm:p-5 space-y-4">


            {/* CHAPTERS / NOTES TABS */}

            <div className="flex items-center gap-1.5 p-1 bg-white/60 border border-[var(--color-border)] rounded-xl">

              <button
                type="button"
                onClick={() => setActiveTab('chapters')}
                className={`flex-1 py-2 rounded-lg text-xs font-semibold text-center transition-all duration-300 ${
                  activeTab === 'chapters'
                    ? 'bg-[var(--color-primary)] text-white shadow-sm'
                    : 'text-[var(--color-text-body)] hover:bg-white'
                }`}
              >
                Chapters
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('notes')}
                className={`flex-1 py-2 rounded-lg text-xs font-semibold text-center transition-all duration-300 ${
                  activeTab === 'notes'
                    ? 'bg-[var(--color-primary)] text-white shadow-sm'
                    : 'text-[var(--color-text-body)] hover:bg-white'
                }`}
              >
                Notes
              </button>

            </div>


            {/* CHAPTERS LIST */}

            {activeTab === 'chapters' && (

              <div className="space-y-2 max-h-[400px] overflow-y-auto pr-1">

                {chapters.length > 0 ? (

                  chapters.map((chapter, index) => {

                    const isSelected =
                      String(chapter.id) === String(
                        selectedChapter?.id
                      );

                    return (

                      <motion.div
                        whileHover={{ scale: 1.01 }}
                        key={chapter.id ?? index}
                        onClick={() => {

                          setSelectedChapterId(chapter.id);

                          setSaveError('');

                        }}
                        className={`p-3.5 rounded-xl border cursor-pointer transition-all flex items-start gap-3 ${
                          isSelected
                            ? 'bg-[var(--color-primary-soft)] border-[var(--color-primary)]/40 shadow-sm'
                            : 'bg-white/50 border-[var(--color-border)] hover:bg-white hover:border-[var(--color-secondary)]/30'
                        }`}
                      >

                        <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 font-bold text-xs transition-colors ${
                          isSelected
                            ? 'bg-[var(--color-primary)] text-white'
                            : 'bg-[var(--color-secondary-soft)] text-[var(--color-secondary)]'
                        }`}>

                          {index + 1}

                        </div>

                        <div className="flex-1 min-w-0">

                          <h4 className={`text-sm font-bold truncate ${
                            isSelected
                              ? 'text-[var(--color-primary)]'
                              : 'text-[var(--color-text)]'
                          }`}>

                            {chapter.title}

                          </h4>

                          <span className="inline-block font-mono text-[11px] font-semibold text-[var(--color-text-muted)] mt-1 bg-white/80 px-2 py-0.5 rounded">

                            {chapter.time || 'Timestamp unavailable'}

                          </span>

                        </div>

                      </motion.div>

                    );

                  })

                ) : (

                  <div className="p-5 text-center text-sm text-[var(--color-text-muted)]">

                    No chapters are available for this video yet.

                  </div>

                )}

              </div>

            )}


            {/* NOTES TAB */}

            {activeTab === 'notes' && (

              <div className="space-y-3 max-h-[400px] overflow-y-auto">

                {noteText.trim() ? (

                  <div className="bg-white/60 border border-[var(--color-border)] rounded-xl p-4">

                    <h4 className="text-sm font-bold mb-2 text-[var(--color-text)]">
                      Saved Notes
                    </h4>

                    <p className="text-sm whitespace-pre-wrap leading-relaxed text-[var(--color-text-body)]">
                      {noteText}
                    </p>

                  </div>

                ) : (

                  <p className="text-sm text-center p-5 text-[var(--color-text-muted)]">
                    No notes have been added for this video yet.
                  </p>

                )}

              </div>

            )}

          </div>


          {/* RIGHT COLUMN */}

          <div className="lg:col-span-7 space-y-5">


            {/* SECTION HEADER */}

            <div className="flex items-center justify-between">

              <span className="text-sm font-bold text-[var(--color-text)]">
                Chapter Details & Editable Notes
              </span>

              <button
                type="button"
                onClick={() => {

                  setNewNoteError('');

                  setNewNoteChapterId(
                    selectedChapter?.id ?? chapters[0]?.id ?? ''
                  );

                  setIsAddModalOpen(true);

                }}
                disabled={chapters.length === 0}
                className="btn-primary flex items-center gap-1.5 py-1.5 px-3 text-xs disabled:opacity-50"
              >

                <Plus className="w-3.5 h-3.5" />

                Add Note

              </button>

            </div>


            {/* SELECTED CHAPTER */}

            {selectedChapter ? (

              <div className="glass-card p-5 space-y-3">

                <div className="flex items-center justify-between gap-3">

                  <h3 className="text-lg font-bold text-[var(--color-text)]">
                    {selectedChapter.title}
                  </h3>

                  <span className="font-mono text-xs font-bold text-[var(--color-secondary)] bg-[var(--color-secondary-soft)] px-2.5 py-1 rounded-md border border-[var(--color-secondary)]/20 shrink-0">

                    {selectedChapter.time || 'Time unavailable'}

                  </span>

                </div>

                <p className="text-sm text-[var(--color-text-body)] leading-relaxed pt-2">

                  {selectedChapter.summary || 'No chapter description available.'}

                </p>

              </div>

            ) : (

              <div className="glass-card p-5 text-sm text-[var(--color-text-muted)]">

                No chapter details are available for this video.

              </div>

            )}


            {/* YOUR NOTES EDITOR */}

            <div className="glass-card p-5 space-y-3">

              <div className="flex items-center justify-between">

                <h4 className="text-sm font-bold text-[var(--color-text)]">
                  Your Notes
                </h4>

                {saveError && (

                  <span className="text-xs font-semibold text-[var(--color-primary)] flex items-center gap-1">

                    <AlertCircle className="w-3 h-3" />

                    {saveError}

                  </span>

                )}

              </div>


              {/* TOOLBAR */}

              <div className="flex items-center gap-1 pb-2 border-b border-[var(--color-border)] text-[var(--color-text-muted)]">

                <button
                  type="button"
                  onClick={() => applyFormatting('**', '**')}
                  className="p-1.5 rounded hover:text-[var(--color-primary)] hover:bg-white transition-colors"
                  title="Bold"
                >

                  <Bold className="w-4 h-4" />

                </button>

                <button
                  type="button"
                  onClick={() => applyFormatting('*', '*')}
                  className="p-1.5 rounded hover:text-[var(--color-primary)] hover:bg-white transition-colors"
                  title="Italic"
                >

                  <Italic className="w-4 h-4" />

                </button>

                <div className="w-[1px] h-4 bg-[var(--color-border)] mx-1" />

                <button
                  type="button"
                  onClick={() => applyFormatting('• ')}
                  className="p-1.5 rounded hover:text-[var(--color-primary)] hover:bg-white transition-colors"
                  title="Bullet List"
                >

                  <List className="w-4 h-4" />

                </button>

                <button
                  type="button"
                  onClick={() => applyFormatting('1. ')}
                  className="p-1.5 rounded hover:text-[var(--color-primary)] hover:bg-white transition-colors"
                  title="Numbered List"
                >

                  <ListOrdered className="w-4 h-4" />

                </button>

              </div>


              {/* TEXTAREA */}

              <textarea
                ref={textareaRef}
                rows={5}
                value={noteText}
                onChange={(e) => {

                  setNoteText(e.target.value);

                  if (saveError) setSaveError('');

                }}
                placeholder="Write your notes here..."
                className="input-glass resize-none font-sans leading-relaxed"
              />


              {/* SAVE BUTTON */}

              <div className="flex items-center justify-end pt-1">

                <button
                  type="button"
                  onClick={handleSaveNote}
                  disabled={isSaving}
                  className="btn-primary flex items-center gap-1.5 py-2 px-5 text-xs disabled:opacity-50"
                >

                  {isSaving
                    ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    : isSaved
                      ? <Check className="w-3.5 h-3.5" />
                      : null
                  }

                  {isSaving
                    ? 'Saving...'
                    : isSaved
                      ? 'Saved!'
                      : 'Save Note'
                  }

                </button>

              </div>

            </div>

          </div>

        </div>

      </div>


      {/* ADD NOTE MODAL */}

      <AnimatePresence>

        {isAddModalOpen && (

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
          >

            <div
              className="fixed inset-0 bg-black/40 backdrop-blur-sm"
              onClick={() => setIsAddModalOpen(false)}
            />

            <motion.div
              initial={{ scale: 0.95, y: 20 }}
              animate={{ scale: 1, y: 0 }}
              exit={{ scale: 0.95, y: 20 }}
              className="relative w-full max-w-md glass-strong rounded-2xl p-6 shadow-2xl z-10 space-y-4"
            >

              <div className="flex items-center justify-between pb-3 border-b border-[var(--color-border)]">

                <h2 className="text-lg font-bold text-[var(--color-text)]">
                  Create New Study Note
                </h2>

                <button
                  type="button"
                  onClick={() => setIsAddModalOpen(false)}
                  className="p-1 rounded-lg text-[var(--color-text-muted)] hover:text-[var(--color-primary)] hover:bg-white transition-colors"
                >

                  <X className="w-4 h-4" />

                </button>

              </div>


              {newNoteError && (

                <div className="p-3 rounded-xl bg-[var(--color-primary-soft)] border border-[var(--color-primary)]/30 text-[var(--color-primary)] text-xs flex items-center gap-2 font-medium">

                  <AlertCircle className="w-4 h-4" />

                  {newNoteError}

                </div>

              )}


              <form
                onSubmit={handleCreateNewNote}
                className="space-y-3.5"
              >

                <div>

                  <label className="block text-xs font-bold text-[var(--color-text)] mb-1">
                    Note Title
                  </label>

                  <input
                    type="text"
                    value={newNoteTitle}
                    onChange={(e) => setNewNoteTitle(e.target.value)}
                    placeholder="e.g., Important Concepts"
                    className="input-glass"
                  />

                </div>


                <div>

                  <label className="block text-xs font-bold text-[var(--color-text)] mb-1">
                    Assign to Chapter
                  </label>

                  <select
                    value={newNoteChapterId}
                    onChange={(e) => setNewNoteChapterId(e.target.value)}
                    className="input-glass cursor-pointer appearance-none"
                  >

                    {chapters.map(chapter => (

                      <option
                        key={chapter.id}
                        value={chapter.id}
                      >

                        {chapter.id}. {chapter.title} ({chapter.time})

                      </option>

                    ))}

                  </select>

                </div>


                <div>

                  <label className="block text-xs font-bold text-[var(--color-text)] mb-1">
                    Content
                  </label>

                  <textarea
                    rows={4}
                    value={newNoteContent}
                    onChange={(e) => setNewNoteContent(e.target.value)}
                    placeholder="Write your observation..."
                    className="input-glass resize-none"
                  />

                </div>


                <div className="flex justify-end gap-2.5 pt-2">

                  <button
                    type="button"
                    onClick={() => setIsAddModalOpen(false)}
                    className="btn-ghost py-2 px-4 text-xs"
                  >

                    Cancel

                  </button>

                  <button
                    type="submit"
                    disabled={isSaving}
                    className="btn-primary py-2 px-5 text-xs disabled:opacity-50"
                  >

                    {isSaving ? 'Saving...' : 'Create Note'}

                  </button>

                </div>

              </form>

            </motion.div>

          </motion.div>

        )}

      </AnimatePresence>

    </AppLayout>

  );

};


export default SummaryNotesPage;
