
import { MOCK_USER, MOCK_HISTORY } from '../data/mockData';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

/**
 * Central API client.
 *
 * Important:
 * - Real video data is fetched from the backend.
 * - No mock video is substituted when a request fails.
 * - Quiz and flashcards always require the selected media ID.
 * - Existing media records are never deleted or modified by these changes.
 */

const getErrorMessage = async (response, fallback) => {
  const data = await response.json().catch(() => ({}));

  return (
    data.detail ||
    data.message ||
    fallback ||
    `Request failed (HTTP ${response.status}).`
  );
};

export const api = {

  // --------------------------------------------------
  // 1. MEDIA
  // --------------------------------------------------

  async getMedia(search = '', type = 'all', sort = 'newest') {
    try {
      const params = new URLSearchParams();

      if (search) params.append('search', search);
      if (type && type !== 'all') params.append('type', type);
      if (sort) params.append('sort_by', sort);

      const res = await fetch(
        `${BASE_URL}/api/media?${params.toString()}`
      );

      if (!res.ok) {
        throw new Error(
          await getErrorMessage(res, 'Unable to fetch media.')
        );
      }

      const data = await res.json();

      if (Array.isArray(data)) return data;
      if (Array.isArray(data.items)) return data.items;
      if (Array.isArray(data.media)) return data.media;
      if (Array.isArray(data.videos)) return data.videos;

      return [];

    } catch (err) {
      console.error('[API] Get media failed:', err);

      // Never substitute mock videos such as IBM.
      return [];
    }
  },

  async getMediaById(id) {
    if (!id) {
      throw new Error('A valid video ID is required.');
    }

    try {
      const res = await fetch(
        `${BASE_URL}/api/media/${encodeURIComponent(id)}`
      );

      if (!res.ok) {
        throw new Error(
          await getErrorMessage(
            res,
            `Unable to load video ${id}.`
          )
        );
      }

      const data = await res.json();

      // Support common backend response formats.
      return data.media || data.item || data;

    } catch (err) {
      console.error('[API] Get media by ID failed:', err);
      throw err;
    }
  },

  async uploadFile(file, customTitle = '', language = 'english') {
    const formData = new FormData();

    formData.append('file', file);

    if (customTitle) {
      formData.append('custom_title', customTitle);
    }

    if (language) {
      formData.append('language', language);
    }

    const res = await fetch(`${BASE_URL}/api/upload`, {
      method: 'POST',
      body: formData
    });

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Upload failed.')
      );
    }

    const data = await res.json();

    return data.media || data;
  },

  async ingestUrl(url, options = {}, language = 'english') {
    const res = await fetch(`${BASE_URL}/api/ingest/url`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        url,
        options,
        language
      })
    });

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'URL ingestion failed.')
      );
    }

    const data = await res.json();

    return data.media || data;
  },

  // --------------------------------------------------
  // PASTE TRANSCRIPT
  // --------------------------------------------------

  async ingestTranscript(
    transcript,
    title = 'Pasted Transcript',
    language = 'english'
  ) {
    if (!transcript || !transcript.trim()) {
      throw new Error('Please paste a transcript.');
    }

    const res = await fetch(
      `${BASE_URL}/api/ingest/transcript`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          transcript: transcript.trim(),
          title,
          language
        })
      }
    );

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(
          res,
          'Transcript processing failed.'
        )
      );
    }

    const data = await res.json();

    return data.media || data;
  },

  async updateNotes(mediaId, notes) {
    if (!mediaId) {
      throw new Error('A video ID is required to update notes.');
    }

    const res = await fetch(
      `${BASE_URL}/api/media/${encodeURIComponent(mediaId)}/notes`,
      {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ notes })
      }
    );

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Failed to save notes.')
      );
    }

    return await res.json();
  },

  async deleteMedia(mediaId) {
    if (!mediaId) {
      throw new Error('A video ID is required.');
    }

    const res = await fetch(
      `${BASE_URL}/api/media/${encodeURIComponent(mediaId)}`,
      {
        method: 'DELETE'
      }
    );

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Failed to delete video.')
      );
    }

    return true;
  },

  // --------------------------------------------------
  // 2. AI CHAT
  // --------------------------------------------------

  async chatWithVideo(mediaId, query, chatHistory = []) {
    if (!mediaId) {
      throw new Error('Please select a video before chatting.');
    }

    const res = await fetch(`${BASE_URL}/api/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        mediaId,
        query,
        chatHistory
      })
    });

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Question failed.')
      );
    }

    const data = await res.json();

    return data.reply || data.response || data.answer || '';
  },

  async refreshVideo(mediaId) {
    if (!mediaId) {
      throw new Error('A video ID is required.');
    }

    const res = await fetch(
      `${BASE_URL}/api/media/${encodeURIComponent(mediaId)}/refresh`,
      {
        method: 'POST'
      }
    );

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Video processing failed.')
      );
    }

    const data = await res.json();

    return data.media || data;
  },

  // --------------------------------------------------
  // 3. QUIZ AND FLASHCARDS
  // --------------------------------------------------

  async getQuiz(mediaId) {
    if (!mediaId) {
      throw new Error(
        'A video must be selected before loading flashcards and quiz.'
      );
    }

    try {
      const res = await fetch(
        `${BASE_URL}/api/quiz/${encodeURIComponent(mediaId)}`
      );

      if (!res.ok) {
        throw new Error(
          await getErrorMessage(
            res,
            'Unable to load flashcards and quiz for this video.'
          )
        );
      }

      const data = await res.json();

      console.log(
        '[API] Quiz data loaded for video:',
        mediaId,
        data
      );

      return data;

    } catch (err) {
      console.error('[API] Get quiz failed:', err);

      // Never return generic mock flashcards or quiz questions.
      throw err;
    }
  },

  async submitQuiz(mediaId, answers) {
    if (!mediaId) {
      throw new Error('A video ID is required to submit the quiz.');
    }

    const res = await fetch(`${BASE_URL}/api/quiz/submit`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        mediaId,
        answers
      })
    });

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Quiz submission failed.')
      );
    }

    return await res.json();
  },

  // --------------------------------------------------
  // 4. HISTORY
  // --------------------------------------------------

  async getHistory() {
    try {
      const res = await fetch(`${BASE_URL}/api/history`);

      if (!res.ok) {
        throw new Error('Unable to fetch history.');
      }

      const data = await res.json();

      return data.items || [];

    } catch (err) {
      console.warn('[API] Backend history unavailable:', err);

      return MOCK_HISTORY;
    }
  },

  async addHistory(entry) {
    try {
      const res = await fetch(`${BASE_URL}/api/history`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(entry)
      });

      if (!res.ok) {
        throw new Error('Unable to save history.');
      }

      return await res.json();

    } catch (err) {
      console.warn('[API] Add history failed:', err);

      return {
        status: 'error',
        entry
      };
    }
  },

  // --------------------------------------------------
  // 5. USER PROFILE
  // --------------------------------------------------

  async getUserProfile() {
    try {
      const res = await fetch(
        `${BASE_URL}/api/user/profile`
      );

      if (!res.ok) {
        throw new Error('Unable to fetch user profile.');
      }

      return await res.json();

    } catch (err) {
      console.warn('[API] User profile unavailable:', err);

      return MOCK_USER;
    }
  },

  async updateUserProfile(userData) {
    try {
      const res = await fetch(
        `${BASE_URL}/api/user/profile`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(userData)
        }
      );

      if (!res.ok) {
        throw new Error('Unable to update user profile.');
      }

      const data = await res.json();

      return data.user || data;

    } catch (err) {
      console.warn('[API] Update profile failed:', err);

      Object.assign(MOCK_USER, userData);

      return MOCK_USER;
    }
  },

  async changePassword(currentPassword, newPassword) {
    const res = await fetch(
      `${BASE_URL}/api/user/change-password`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          currentPassword,
          newPassword
        })
      }
    );

    if (!res.ok) {
      throw new Error(
        await getErrorMessage(res, 'Password update failed.')
      );
    }

    return await res.json();
  }
};

export default api;
