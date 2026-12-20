
import React, { useEffect, useState } from 'react';
import { invoke } from '@forge/bridge';

function extractDescription(node) {
  if (!node) {
    return '';
  }

  if (typeof node === 'string') {
    return node;
  }

  if (Array.isArray(node)) {
    return node.map(extractDescription).join('');
  }

  if (node.type === 'text') {
    return node.text || '';
  }

  if (node.type === 'hardBreak') {
    return '\n';
  }

  if (node.type === 'status') {
    return node.attrs?.text || '';
  }

  const content = extractDescription(node.content);

  if (node.type === 'listItem') {
    return '• ' + content.trim() + '\n';
  }

  if (
    node.type === 'paragraph' ||
    node.type === 'heading' ||
    node.type === 'codeBlock'
  ) {
    return content + '\n';
  }

  return content;
}

function App() {
  const [issue, setIssue] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const loadIssue = async () => {
      try {
        setLoading(true);
        setError('');

        const result = await invoke('getIssueContext');
        setIssue(result);
      } catch (err) {
        console.error('Failed to load Jira issue:', err);
        setError('Unable to load Jira issue details.');
      } finally {
        setLoading(false);
      }
    };

    loadIssue();
  }, []);

  if (loading) {
    return <div style={{ padding: '20px' }}>Loading Jira issue...</div>;
  }

  if (error) {
    return <div style={{ padding: '20px' }}>{error}</div>;
  }

  if (!issue) {
    return <div style={{ padding: '20px' }}>No issue information available.</div>;
  }

  const description = typeof issue.description === 'string'
    ? issue.description
    : extractDescription(issue.description);

  return (
    <div style={{ padding: '20px', fontFamily: 'Arial, sans-serif' }}>
      <h2>Incidra36</h2>
      <p>AI Incident Investigation</p>

      <hr />

      <h3>{issue.key}: {issue.summary}</h3>

      <p><strong>Status:</strong> {issue.status}</p>
      <p><strong>Priority:</strong> {issue.priority}</p>
      <p><strong>Issue Type:</strong> {issue.issueType}</p>

      <h4>Description</h4>
      <p style={{ whiteSpace: 'pre-wrap', lineHeight: '1.6' }}>
        {description || 'No description provided.'}
      </p>

      <h4>Labels</h4>
      <p>
        {issue.labels.length > 0
          ? issue.labels.join(', ')
          : 'No labels'}
      </p>
    </div>
  );
}

export default App;
