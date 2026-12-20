import Resolver from '@forge/resolver';
import api, { route } from '@forge/api';

const resolver = new Resolver();

resolver.define('getIssueContext', async (req) => {
  const issueKey = req.context.extension.issue.key;

  const response = await api.asUser().requestJira(
    route`/rest/api/3/issue/${issueKey}?fields=summary,description,status,priority,issuetype,labels`
  );

  if (!response.ok) {
    throw new Error(`Failed to retrieve Jira issue: ${response.status}`);
  }

  const data = await response.json();
  const fields = data.fields;

  return {
    key: data.key,
    summary: fields.summary || '',
    description: fields.description || null,
    status: fields.status?.name || 'Unknown',
    priority: fields.priority?.name || 'Unassigned',
    issueType: fields.issuetype?.name || 'Unknown',
    labels: fields.labels || []
  };
});

export const handler = resolver.getDefinitions();
