import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';

function RegistryApplications({ applications }) {
    const [query, setQuery] = useState('');
    const [status, setStatus] = useState('');
    const term = query.trim().toLowerCase();
    const visible = applications.filter(application =>
        (!status || application.status === status) &&
        `${application.unit} ${application.building}`.toLowerCase().includes(term)
    );
    const statuses = [...new Set(applications.map(application => application.status))].sort();
    const counts = applications.reduce((totals, application) => {
        totals[application.status] = (totals[application.status] || 0) + 1;
        return totals;
    }, Object.create(null));

    return <>
        <div className="registry-panel-heading">
            <h2 id="registry-applications-title">Applications</h2>
            <span aria-live="polite">{visible.length} of {applications.length}</span>
        </div>
        {applications.length > 0 && <div className="registry-filters">
            <label>
                Search applications
                <input type="search" placeholder="Unit or building" value={query}
                    onChange={event => setQuery(event.target.value)} />
            </label>
            <label>
                Status
                <select value={status} onChange={event => setStatus(event.target.value)}>
                    <option value="">All statuses</option>
                    {statuses.map(value => <option key={value} value={value}>{value} ({counts[value]})</option>)}
                </select>
            </label>
        </div>}
        {(query || status) && <button className="registry-reset" type="button" onClick={() => {
            setQuery('');
            setStatus('');
        }}>Clear filters</button>}
        {visible.length > 0 ? <ul className="registry-application-list">
            {visible.map(application => <li key={application.url}>
                <a href={application.url}>
                    <span><strong>{application.unit}</strong><small>{application.building}</small></span>
                    <span className="registry-application-meta">
                        <span className="registry-status" data-state={application.state}>{application.status}</span>
                        <small>{application.date}</small>
                    </span>
                </a>
            </li>)}
        </ul> : <p className="registry-empty">
            {applications.length ? 'No applications match these filters.' : 'No applications yet. Your submissions will appear here.'}
        </p>}
    </>;
}

const container = document.getElementById('registry-applications');
const applications = JSON.parse(document.getElementById('registry-application-data').textContent);
createRoot(container).render(<RegistryApplications applications={applications} />);
