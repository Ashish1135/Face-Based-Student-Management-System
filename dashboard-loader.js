let dashboardState = null;

async function loadDashboardData() {
  try {
    const response = await fetch('/api/student/dashboard', {
      credentials: 'same-origin'
    });

    if (response.status === 401 || response.status === 403) {
      localStorage.clear();
      window.location.href = '/';
      return;
    }

    if (!response.ok) {
      throw new Error('Failed to load dashboard data');
    }

    dashboardState = await response.json();
    window.dashboardData = dashboardState;

    cacheStudentForDisplay(dashboardState.student);
    renderStudentChrome(dashboardState.student);
    renderDashboardSummary(dashboardState);
    renderTimetable(dashboardState.timetable || []);
    renderCourses(dashboardState);
    renderFees(dashboardState);
    renderQuizzes(dashboardState);
    renderAssignments(dashboardState);
    renderDashboardNotifications(dashboardState);
    if (typeof renderCalendar === 'function') renderCalendar(dashboardState.calendar_events || []);
    renderTickets(dashboardState);
    renderFaceAttendance(dashboardState);
    updateDashboardCharts(dashboardState);
    startAttendanceWindowTicker();

    if (!dashboardState.student.has_face_data) {
      showFaceVerificationPrompt();
    }
  } catch (error) {
    console.error('Error loading dashboard:', error);
    alert('Failed to load dashboard data. Please login again.');
    localStorage.clear();
    window.location.href = '/';
  }
}

function cacheStudentForDisplay(student) {
  localStorage.setItem('studentName', student.name || '');
  localStorage.setItem('studentEmail', student.email || '');
  localStorage.setItem('studentRoll', student.roll_no || '');
  localStorage.setItem('studentDepartment', student.department || '');
  localStorage.setItem('studentSemester', student.semester || '');
  localStorage.setItem('studentBatch', student.batch || '');
  localStorage.setItem('studentCGPA', student.cgpa || 0);
  localStorage.setItem('hasFaceData', student.has_face_data ? 'true' : 'false');
}

function renderStudentChrome(student) {
  const initials = getInitials(student.name);
  const firstName = (student.name || 'Student').split(' ')[0];

  document.querySelectorAll('.s-avatar, .welcome-avatar, .nav-avatar').forEach(el => {
    el.textContent = initials;
  });

  setText('userName', student.name);
  setText('userRole', `${student.roll_no || ''} - Sem ${student.semester || ''}`);

  const welcomeBanner = document.querySelector('.welcome-text');
  if (welcomeBanner) {
    welcomeBanner.innerHTML = `
      <h2>Welcome back, ${escapeHtml(firstName)}</h2>
      <p>${escapeHtml(student.department || '')} - Semester ${escapeHtml(student.semester || '')}</p>
      <div class="welcome-meta">Roll No: ${escapeHtml(student.roll_no || '')} - Batch ${escapeHtml(student.batch || '')}</div>
    `;
  }
}

function renderDashboardSummary(data) {
  const statCards = document.querySelectorAll('#page-dashboard .stats-grid .stat-card');
  if (statCards[0]) statCards[0].querySelector('.stat-value').textContent = `${Math.round(data.attendance_percentage || 0)}%`;
  if (statCards[1]) statCards[1].querySelector('.stat-value').textContent = Number(data.student.cgpa || 0).toFixed(1);
  if (statCards[2]) statCards[2].querySelector('.stat-value').textContent = formatCurrencyCompact(data.pending_fees || 0);
  if (statCards[3]) statCards[3].querySelector('.stat-value').textContent = String(data.course_count || 0);
  if (statCards[0]) statCards[0].querySelector('.stat-change').innerHTML = `<i class="fas fa-calendar-check"></i> ${data.present_classes || 0}/${data.total_classes || 0} marked present`;
  if (statCards[1]) statCards[1].querySelector('.stat-change').innerHTML = '<i class="fas fa-graduation-cap"></i> Current semester';
  if (statCards[2]) statCards[2].querySelector('.stat-change').innerHTML = `<i class="fas fa-file-invoice"></i> ${formatCurrency(data.fee_summary?.total || 0)} total`;
  if (statCards[3]) statCards[3].querySelector('.stat-change').innerHTML = '<i class="fas fa-layer-group"></i> Enrolled courses';

  const grids = document.querySelectorAll('#page-dashboard > .grid-2');
  const bottomCards = grids[grids.length - 1]?.querySelectorAll(':scope > .card') || [];
  const activityCard = bottomCards[0];
  const todayCard = bottomCards[1];

  if (activityCard) {
    const activities = (data.recent_activity || []).map(attendance => {
      const course = attendance.class?.course?.name || 'Class';
      return `
        <div class="activity-item">
          <div class="activity-dot" style="background:${attendance.status === 'Present' ? 'var(--accent)' : 'var(--secondary)'}"></div>
          <div>
            <div class="activity-text">Attendance ${escapeHtml(attendance.status)} - ${escapeHtml(course)}</div>
            <div class="activity-time">${formatDate(attendance.date)} ${escapeHtml(attendance.time || '')}</div>
          </div>
        </div>
      `;
    }).join('') || emptyState('No recent attendance activity');

    activityCard.innerHTML = `
      <div class="section-header"><span class="section-title">Recent Activity</span></div>
      ${activities}
    `;
  }

  if (todayCard) {
    const markedIds = new Set(data.today_attendance_class_ids || []);
    const todayRows = (data.today_classes || []).map(classItem => {
      const state = getAttendanceState(classItem, markedIds);
      const meta = attendanceStateMeta(state);
      return `
        <div class="class-item">
          <div class="class-time">${escapeHtml(classItem.start_time || '')}</div>
          <div>
            <div class="class-name">${escapeHtml(classItem.course?.name || 'Class')}</div>
            <div class="class-room">${escapeHtml(classItem.room || '')} - ${escapeHtml(classItem.course?.professor || '')}</div>
          </div>
          <span class="class-badge" style="background:rgba(108,99,255,0.15);color:${meta.color}">${meta.label}</span>
        </div>
      `;
    }).join('') || emptyState('No classes scheduled today');

    todayCard.innerHTML = `
      <div class="section-header">
        <span class="section-title">Today's Classes</span>
        <span class="section-link" onclick="showPage('timetable',document.querySelector('[onclick*=timetable]'))">Full Timetable</span>
      </div>
      ${todayRows}
    `;
  }
}

function renderTimetable(classItems) {
  const tbody = document.getElementById('timetableBody');
  if (!tbody) return;

  const fixedSlots = [
    { label: '09:00-10:00', start: '09:00', lunch: false },
    { label: '10:00-11:00', start: '10:00', lunch: false },
    { label: '11:00-12:00', start: '11:00', lunch: false },
    { label: '12:00-13:00', start: '12:00', lunch: true },
    { label: '14:00-15:00', start: '14:00', lunch: false },
    { label: '15:00-16:00', start: '15:00', lunch: false }
  ];
  const dayCount = 6;

  if (!classItems.length) {
    tbody.innerHTML = `<tr><td colspan="7">${emptyState('No timetable entries found')}</td></tr>`;
    return;
  }

  tbody.innerHTML = fixedSlots.map(slot => {
    const cells = [];
    for (let day = 0; day < dayCount; day++) {
      if (slot.lunch) {
        cells.push('<td style="color:var(--text-muted);font-size:12px">Lunch Break</td>');
        continue;
      }

      const classItem = classItems.find(item => item.day_of_week === day && timeWithinSlot(slot.start, item.start_time, item.end_time));
      cells.push(classItem ? `
        <td>
          <div class="subject-cell" style="background:rgba(108,99,255,0.16);color:var(--primary)">
            ${escapeHtml(classItem.course?.name || 'Class')}<br>
            <span style="font-size:10px;color:var(--text-muted)">${escapeHtml(classItem.class_type || 'Lecture')} - ${escapeHtml(classItem.room || '')}</span>
          </div>
        </td>
      ` : '<td style="color:var(--text-muted);font-size:12px">FREE</td>');
    }
    return `<tr><td class="time-col">${escapeHtml(slot.label)}</td>${cells.join('')}</tr>`;
  }).join('');
}

function renderCourses(data) {
  const grid = document.querySelector('#page-courses .courses-grid');
  if (!grid) return;

  const courses = data.courses || [];
  grid.innerHTML = courses.map((enrollment, index) => {
    const course = enrollment.course || {};
    const attendance = (data.attendance_by_course || []).find(item => item.course?.id === course.id);
    const percent = attendance ? attendance.percentage : 0;
    const color = colorForIndex(index);

    return `
      <div class="course-card">
        <div class="course-header">
          <div class="course-icon" style="background:${color.bg};color:${color.fg}"><i class="fas fa-book"></i></div>
          <div>
            <div class="course-name">${escapeHtml(course.name || 'Course')}</div>
            <div class="course-prof">${escapeHtml(course.professor || '')}</div>
          </div>
        </div>
        <div class="progress-bar"><div class="progress-fill" style="width:${percent}%;background:${color.fg}"></div></div>
        <div class="course-meta">
          <span>${percent}% Attendance</span>
          <span>${escapeHtml(course.credits || 0)} Credits</span>
          <span class="grade-badge" style="background:rgba(67,233,123,0.15);color:var(--accent)">${escapeHtml(enrollment.grade || 'IP')}</span>
        </div>
      </div>
    `;
  }).join('') || emptyState('No enrolled courses found');

  const headerMeta = document.querySelector('#page-courses .section-header span[style*="text-muted"]');
  if (headerMeta) {
    const credits = courses.reduce((sum, enrollment) => sum + Number(enrollment.course?.credits || 0), 0);
    headerMeta.textContent = `${courses.length} Active Courses - ${credits} Credits`;
  }

  const attendanceBody = document.querySelector('#page-courses .attendance-table tbody');
  if (attendanceBody) {
    attendanceBody.innerHTML = (data.attendance_by_course || []).map(item => {
      const percent = item.percentage || 0;
      const status = percent >= 85 ? 'Good' : percent >= 75 ? 'Average' : 'Low';
      const badge = percent >= 85 ? 'badge-success' : percent >= 75 ? 'badge-warning' : 'badge-danger';
      return `
        <tr>
          <td>${escapeHtml(item.course?.name || 'Course')}</td>
          <td>${item.total}</td>
          <td>${item.present}</td>
          <td><div class="att-bar"><div class="att-fill" style="width:${percent}%;background:${percent >= 75 ? 'var(--accent)' : 'var(--secondary)'}"></div></div> ${percent}%</td>
          <td><span class="status-badge ${badge}">${status}</span></td>
        </tr>
      `;
    }).join('') || `<tr><td colspan="5">${emptyState('No attendance records found')}</td></tr>`;
  }
}

function renderFees(data) {
  const summary = data.fee_summary || {};
  const feeAmounts = document.querySelectorAll('#page-fees .fee-amount');
  if (feeAmounts[0]) feeAmounts[0].textContent = formatCurrency(summary.total_pending || 0);
  if (feeAmounts[1]) feeAmounts[1].textContent = formatCurrency(summary.total_paid || 0);
  if (feeAmounts[2]) feeAmounts[2].textContent = formatCurrency(summary.total || 0);

  const tbody = document.querySelector('#page-fees table.data-table tbody');
  if (tbody) {
    tbody.innerHTML = (data.fees || []).map(fee => `
      <tr>
        <td>#${escapeHtml(fee.receipt_no || '')}</td>
        <td>${escapeHtml(fee.description || '')}</td>
        <td>${formatCurrency(fee.amount || 0)}</td>
        <td>${formatDate(fee.transaction_date || fee.due_date || fee.created_at)}</td>
        <td>${escapeHtml(fee.payment_mode || '-')}</td>
        <td><span class="status-badge ${fee.status === 'Paid' ? 'badge-success' : fee.status === 'Pending' ? 'badge-danger' : 'badge-warning'}">${escapeHtml(fee.status || '')}</span></td>
      </tr>
    `).join('') || `<tr><td colspan="6">${emptyState('No fee transactions found')}</td></tr>`;
  }
}

function renderQuizzes(data) {
  const quizzes = data.quizzes || [];
  const past = quizzes.filter(quiz => quiz.status === 'Completed' || quiz.status === 'Past');
  const active = quizzes.filter(quiz => quiz.status === 'Active');
  const upcoming = quizzes.filter(quiz => quiz.status === 'Upcoming');
  const completed = quizzes.filter(quiz => quiz.status === 'Completed');
  const scores = completed.map(quiz => Number(quiz.attempt?.percentage || 0));

  const stats = document.querySelectorAll('#page-quizzes .stats-grid .stat-value');
  if (stats[0]) stats[0].textContent = String(past.length);
  if (stats[1]) stats[1].textContent = String(active.length);
  if (stats[2]) stats[2].textContent = String(upcoming.length);
  if (stats[3]) stats[3].textContent = String(quizzes.length);

  const grid = document.querySelector('#page-quizzes .quiz-grid');
  if (!grid) return;

  grid.innerHTML = quizzes.map(quiz => {
    const completedQuiz = quiz.status === 'Completed';
    const activeQuiz = quiz.status === 'Active';
    const percentage = Number(quiz.attempt?.percentage || 0);
    const statusClass = quizStatusBadge(quiz.status);
    const actionLabel = completedQuiz ? 'Review' : activeQuiz ? 'Open' : quiz.status === 'Past' ? 'View' : 'Preview';
    return `
      <div class="quiz-card">
        <div style="display:flex;justify-content:space-between;align-items:start;margin-bottom:8px">
          <div class="quiz-subject">${escapeHtml(quiz.title || 'Quiz')}</div>
          <span class="status-badge ${statusClass}">${escapeHtml(quiz.status)}</span>
        </div>
        <div class="quiz-meta"><i class="fas fa-book"></i> ${escapeHtml(quiz.course?.name || '')}</div>
        <div class="quiz-meta"><i class="fas fa-calendar"></i> ${formatDate(quiz.scheduled_at || quiz.date)}</div>
        <div class="quiz-meta"><i class="fas fa-clock"></i> ${escapeHtml(quiz.duration_minutes || 0)} mins</div>
        <div class="quiz-meta"><i class="fas fa-question-circle"></i> ${escapeHtml(quiz.question_count || 0)} Questions</div>
        <div class="quiz-score" style="${completedQuiz ? '' : 'color:var(--text-muted)'}">${completedQuiz ? `${Math.round(percentage)}%` : '--'}</div>
        <div class="progress-bar"><div class="progress-fill" style="width:${completedQuiz ? percentage : 0}%;background:var(--accent)"></div></div>
        <button class="btn ${activeQuiz ? 'btn-primary' : 'btn-secondary'} btn-sm" style="margin-top:12px;width:100%" onclick="openQuizModal(${quiz.id})">
          <i class="fas ${activeQuiz ? 'fa-play' : 'fa-eye'}"></i> ${actionLabel} Quiz
        </button>
      </div>
    `;
  }).join('') || emptyState('No quizzes found for enrolled courses');
}

function renderAssignments(data) {
  const page = document.getElementById('page-assignments');
  if (!page) return;
  const assignments = data.assignments || [];
  const past = assignments.filter(assignment => assignment.status === 'Past');
  const active = assignments.filter(assignment => assignment.status === 'Active');
  const upcoming = assignments.filter(assignment => assignment.status === 'Upcoming');

  const stats = page.querySelectorAll('.stats-grid .stat-value');
  if (stats[0]) stats[0].textContent = String(past.length);
  if (stats[1]) stats[1].textContent = String(active.length);
  if (stats[2]) stats[2].textContent = String(upcoming.length);
  if (stats[3]) stats[3].textContent = String(assignments.length);

  const tbody = document.getElementById('assignmentsTableBody');
  if (!tbody) return;

  tbody.innerHTML = assignments.map(assignment => `
    <tr>
      <td>${escapeHtml(assignment.title || '')}</td>
      <td>${escapeHtml(assignment.course?.name || '')}</td>
      <td>${formatDate(assignment.due_date || assignment.date)}</td>
      <td>${escapeHtml(assignment.marks || assignment.total_marks || 0)}</td>
      <td>${escapeHtml(assignment.duration || assignment.duration_minutes || 0)} mins</td>
      <td><span class="status-badge ${assignmentStatusBadge(assignment.status)}">${escapeHtml(assignment.status || 'Open')}</span></td>
    </tr>
  `).join('') || `<tr><td colspan="6">${emptyState('No assignments found')}</td></tr>`;
}

function renderDashboardNotifications(data) {
  const dropdown = document.getElementById('notifDropdown');
  if (!dropdown) return;

  const notifications = data.notifications || [];
  window.dashboardNotifications = notifications;
  const unreadCount = notifications.filter(notification => notification.unread).length;

  const badge = document.querySelector('.navbar .nbadge');
  if (badge) {
    badge.textContent = unreadCount;
    badge.style.display = unreadCount > 0 ? 'flex' : 'none';
  }

  dropdown.innerHTML = `
    <div class="notif-header">
      <span>Notifications</span>
      <span class="notif-count">${unreadCount > 0 ? `${unreadCount} new` : 'No new'}</span>
    </div>
    ${notifications.map(notification => {
      const tone = notificationTone(notification.tone);
      return `
        <div class="notif-item" onclick="openDashboardNotification('${escapeHtml(notification.link || 'dashboard')}')">
          <div class="notif-icon" style="background:${tone.bg};color:${tone.color}">
            <i class="fas ${escapeHtml(notification.icon || 'fa-bell')}"></i>
          </div>
          <div>
            <div class="notif-text">${escapeHtml(notification.title || '')}</div>
            <div class="notif-time">${escapeHtml(notification.time || '')}</div>
          </div>
          ${notification.unread ? '<div class="notif-badge unread"></div>' : ''}
        </div>
      `;
    }).join('') || emptyState('No notifications')}
    <div class="notif-footer">
      <a href="#" onclick="markDashboardNotificationsRead(); return false;">Mark all as read</a>
    </div>
  `;
}

function openDashboardNotification(page) {
  document.getElementById('notifDropdown')?.classList.remove('show');
  const navItem = document.querySelector(`[onclick*="'${page}'"]`);
  if (navItem && typeof showPage === 'function') {
    showPage(page, navItem);
  }
}

function markDashboardNotificationsRead() {
  (window.dashboardNotifications || []).forEach(notification => {
    notification.unread = false;
  });
  if (dashboardState) renderDashboardNotifications(dashboardState);
}

function notificationTone(tone) {
  const tones = {
    primary: { bg: 'rgba(108,99,255,0.15)', color: 'var(--primary)' },
    danger: { bg: 'rgba(255,101,132,0.15)', color: 'var(--secondary)' },
    success: { bg: 'rgba(67,233,123,0.15)', color: 'var(--accent)' }
  };
  return tones[tone] || tones.primary;
}

function renderTickets(data) {
  const page = document.getElementById('page-tickets');
  if (!page) return;

  const tickets = data.tickets || [];
  const stats = page.querySelectorAll('.stats-grid .stat-value');
  if (stats[0]) stats[0].textContent = String(tickets.length);
  if (stats[1]) stats[1].textContent = String(tickets.filter(ticket => ticket.status === 'Open').length);
  if (stats[2]) stats[2].textContent = String(tickets.filter(ticket => ticket.status === 'Resolved' || ticket.status === 'Closed').length);
  if (stats[3]) stats[3].textContent = String(tickets.filter(ticket => ticket.status === 'In Progress').length);

  const list = document.getElementById('ticketsList');
  if (!list) return;

  list.innerHTML = tickets.map(ticket => `
    <div class="ticket-item">
      <div style="flex:1">
        <div class="ticket-id">#${escapeHtml(ticket.ticket_no || '')}</div>
        <div class="ticket-title">${escapeHtml(ticket.subject || '')}</div>
        <div class="ticket-meta"><i class="fas fa-tag"></i> ${escapeHtml(ticket.category || 'Other')} - <i class="fas fa-calendar"></i> ${formatDate(ticket.created_at)}</div>
      </div>
      <span class="status-badge ${ticketBadgeClass(ticket.status)}">${escapeHtml(ticket.status || '')}</span>
    </div>
  `).join('') || emptyState('No support tickets found');
}

function renderFaceAttendance(data) {
  const todayIds = new Set(data.today_attendance_class_ids || []);
  const todayClasses = data.today_classes || [];
  const now = new Date();
  const classesWithState = todayClasses.map(classItem => ({
    ...classItem,
    attendance_state: getAttendanceState(classItem, todayIds, now)
  }));
  const presentToday = classesWithState.filter(classItem => classItem.attendance_state === 'marked').length;
  const missedToday = classesWithState.filter(classItem => classItem.attendance_state === 'missed').length;

  setText('presentCount', presentToday);
  setText('absentCount', missedToday);
  setText('faceOverallAttendance', `${Math.round(data.attendance_percentage || 0)}%`);
  renderAttendanceWindowInfo(data);

  const faceLog = document.getElementById('faceLog');
  if (faceLog) {
    faceLog.innerHTML = classesWithState.map(classItem => {
      const meta = attendanceStateMeta(classItem.attendance_state);
      return `
        <div class="face-log-item">
          <span class="face-log-time">${escapeHtml(classItem.start_time || '')}-${escapeHtml(classItem.end_time || '')}</span>
          <span style="color:${meta.color}">
            <i class="fas ${meta.icon}"></i>
            ${escapeHtml(classItem.course?.name || 'Class')} - ${meta.label}
          </span>
        </div>
      `;
    }).join('') || emptyState('No classes scheduled today');
  }

  const records = document.getElementById('attendanceRecords');
  if (records) {
    records.innerHTML = (data.attendances || []).map(attendance => `
      <tr>
        <td>${formatDate(attendance.date)}</td>
        <td>${escapeHtml(attendance.class?.course?.name || 'Class')}</td>
        <td>${escapeHtml(attendance.time || '')}</td>
        <td><span class="status-badge badge-info"><i class="fas fa-camera"></i> ${escapeHtml(attendance.verification_method || '')}</span></td>
        <td><span class="status-badge ${attendance.status === 'Present' ? 'badge-success' : 'badge-danger'}">${escapeHtml(attendance.status || '')}</span></td>
      </tr>
    `).join('') || `<tr><td colspan="5">${emptyState('No attendance records found')}</td></tr>`;
  }
}

function updateDashboardCharts(data) {
  if (typeof charts !== 'object') return;

  const attendanceLabels = (data.attendance_by_course || []).map(item => item.course?.name || 'Course');
  const attendanceData = (data.attendance_by_course || []).map(item => item.percentage || 0);
  updateChart('attendance', attendanceLabels, [{ data: attendanceData }]);

  const feeBreakdown = buildFeeBreakdown(data);
  updateChart('fee', feeBreakdown.labels, [{ data: feeBreakdown.data }]);

  const feeTimeline = buildFeeTimeline(data.fees || []);
  updateChart('feeTimeline', feeTimeline.labels, [
    { data: feeTimeline.paid },
    { data: feeTimeline.due }
  ]);

  const week = buildWeeklyAttendance(data.attendances || []);
  updateChart('faceAtt', week.labels, [
    { data: week.present },
    { data: week.absent }
  ]);
}

function updateChart(name, labels, datasets) {
  const chart = charts[name];
  if (!chart || !labels.length) return;

  chart.data.labels = labels;
  datasets.forEach((dataset, index) => {
    if (chart.data.datasets[index]) {
      chart.data.datasets[index].data = dataset.data;
    }
  });
  chart.update();
}

function buildFeeBreakdown(data) {
  const summary = data.fee_summary || {};
  const rows = [
    { label: 'Paid', value: Number(summary.total_paid || 0) },
    { label: 'Pending', value: Number(summary.total_pending || 0) }
  ].filter(row => row.value > 0);

  if (!rows.length) rows.push({ label: 'No dues', value: 1 });

  return {
    labels: rows.map(row => row.label),
    data: rows.map(row => row.value)
  };
}

function buildFeeTimeline(fees) {
  const months = new Map();

  fees.forEach(fee => {
    const dateValue = fee.status === 'Paid'
      ? (fee.transaction_date || fee.created_at)
      : (fee.due_date || fee.created_at);
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return;

    const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
    if (!months.has(key)) {
      months.set(key, {
        label: date.toLocaleDateString('en-IN', { month: 'short', year: 'numeric' }),
        paid: 0,
        due: 0
      });
    }

    const bucket = months.get(key);
    if (fee.status === 'Paid') bucket.paid += Number(fee.amount || 0);
    else bucket.due += Number(fee.amount || 0);
  });

  const rows = Array.from(months.entries())
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([, value]) => value);

  return {
    labels: rows.map(row => row.label),
    paid: rows.map(row => row.paid),
    due: rows.map(row => row.due)
  };
}

function buildWeeklyAttendance(attendances) {
  const labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'];
  const present = [0, 0, 0, 0, 0];
  const absent = [0, 0, 0, 0, 0];

  attendances.forEach(attendance => {
    const day = new Date(attendance.date).getDay() - 1;
    if (day < 0 || day > 4) return;
    if (attendance.status === 'Present') present[day]++;
    else absent[day]++;
  });

  return { labels, present, absent };
}

function backendWeekday(date) {
  return (date.getDay() + 6) % 7;
}

function classWindowDate(classItem, key, now = new Date()) {
  const [hours, minutes] = String(classItem[key] || '00:00').split(':').map(Number);
  return new Date(now.getFullYear(), now.getMonth(), now.getDate(), hours || 0, minutes || 0, 0, 0);
}

function getAttendanceState(classItem, markedIds = new Set(), now = new Date()) {
  if (markedIds.has(classItem.id)) return 'marked';
  if (classItem.day_of_week !== backendWeekday(now)) return 'closed';

  const start = classWindowDate(classItem, 'start_time', now);
  const end = classWindowDate(classItem, 'end_time', now);
  if (now < start) return 'upcoming';
  if (now >= end) return 'missed';
  return 'open';
}

function attendanceStateMeta(state) {
  const states = {
    marked: { label: 'Present', icon: 'fa-check-circle', color: 'var(--accent)' },
    open: { label: 'Open now', icon: 'fa-fingerprint', color: 'var(--primary)' },
    upcoming: { label: 'Upcoming', icon: 'fa-clock', color: 'var(--text-muted)' },
    missed: { label: 'Missed', icon: 'fa-times-circle', color: 'var(--secondary)' },
    closed: { label: 'Closed', icon: 'fa-ban', color: 'var(--text-muted)' }
  };
  return states[state] || states.closed;
}

function getOpenAttendanceClass() {
  if (!dashboardState) return null;
  const markedIds = new Set(dashboardState.today_attendance_class_ids || []);
  return (dashboardState.today_classes || []).find(classItem => getAttendanceState(classItem, markedIds) === 'open') || null;
}

function getNextAttendanceClassId() {
  const openClass = getOpenAttendanceClass();
  return openClass ? openClass.id : null;
}

function getAttendanceWindowMessage() {
  if (!dashboardState) return 'Loading lecture timings. Please try again in a moment.';
  const openClass = getOpenAttendanceClass();
  if (openClass) {
    return `Attendance is open for ${openClass.course?.name || 'the current lecture'} until ${openClass.end_time}.`;
  }

  const markedIds = new Set(dashboardState.today_attendance_class_ids || []);
  const now = new Date();
  const nextClass = (dashboardState.today_classes || []).find(classItem => getAttendanceState(classItem, markedIds, now) === 'upcoming');
  if (nextClass) {
    return `Attendance opens at ${nextClass.start_time} for ${nextClass.course?.name || 'the next lecture'}.`;
  }

  return dashboardState.attendance_window?.message || 'No lecture attendance window is open right now.';
}

function renderAttendanceWindowInfo(data) {
  const card = document.getElementById('attendanceWindowInfo');
  if (!card) return;

  const openClass = getOpenAttendanceClass();
  const title = card.querySelector('.attendance-window-title');
  const sub = card.querySelector('.attendance-window-sub');
  const icon = card.querySelector('i');
  const message = getAttendanceWindowMessage();

  if (openClass) {
    if (title) title.textContent = 'Attendance window open';
    if (sub) sub.textContent = `${openClass.course?.name || 'Current lecture'} runs ${openClass.start_time}-${openClass.end_time} in ${openClass.room || 'classroom'}.`;
    if (icon) {
      icon.className = 'fas fa-fingerprint';
      icon.style.color = 'var(--accent)';
    }
  } else {
    if (title) title.textContent = 'Attendance window closed';
    if (sub) sub.textContent = message;
    if (icon) {
      icon.className = 'fas fa-clock';
      icon.style.color = 'var(--secondary)';
    }
  }

  const scanBtn = document.getElementById('scanBtn');
  if (scanBtn && typeof stream !== 'undefined' && stream) {
    scanBtn.disabled = !openClass;
  }
}

function startAttendanceWindowTicker() {
  if (window.attendanceWindowTicker) return;
  window.attendanceWindowTicker = setInterval(() => {
    if (!dashboardState) return;
    renderFaceAttendance(dashboardState);
  }, 30000);
}

function showFaceVerificationPrompt() {
  if (localStorage.getItem('facePromptDismissed')) return;

  const banner = document.createElement('div');
  banner.style.cssText = `
    position: fixed;
    top: 80px;
    right: 24px;
    background: var(--card);
    color: var(--text);
    padding: 16px 20px;
    border-radius: 8px;
    border: 1px solid var(--border);
    box-shadow: var(--shadow);
    z-index: 1000;
    max-width: 360px;
  `;

  banner.innerHTML = `
    <div style="display:flex;align-items:start;gap:12px;">
      <i class="fas fa-camera" style="font-size:22px;color:var(--primary);margin-top:2px;"></i>
      <div style="flex:1;">
        <div style="font-weight:600;margin-bottom:4px;">Enable Face Verification</div>
        <div style="font-size:13px;color:var(--text-muted);margin-bottom:12px;">Add three verified face photos for secure login and attendance.</div>
        <div style="display:flex;gap:8px;">
          <button onclick="goToFaceVerification()" class="btn btn-primary btn-sm">Enable</button>
          <button onclick="dismissFacePrompt()" class="btn btn-secondary btn-sm">Later</button>
        </div>
      </div>
      <button onclick="dismissFacePrompt()" style="background:none;border:none;color:var(--text);cursor:pointer;font-size:18px;">&times;</button>
    </div>
  `;

  banner.dataset.facePrompt = 'true';
  document.body.appendChild(banner);
}

function goToFaceVerification() {
  dismissFacePrompt();
  window.location.href = '/face-verify';
}

function dismissFacePrompt() {
  document.querySelector('[data-face-prompt="true"]')?.remove();
  localStorage.setItem('facePromptDismissed', 'true');
}

async function openQuizModal(quizId) {
  const modal = document.getElementById('quizModal');
  const title = document.getElementById('quizModalTitle');
  const body = document.getElementById('quizModalBody');
  if (!modal || !title || !body) return;

  try {
    const response = await fetch(`/api/quizzes/${quizId}`, { credentials: 'same-origin' });
    const quiz = await response.json();
    if (!response.ok) throw new Error(quiz.message || 'Unable to load quiz');

    title.textContent = quiz.title || 'Quiz';
    body.innerHTML = (quiz.questions || []).map((question, index) => `
      <div class="question-block">
        <div class="question-text">Q${index + 1}. ${escapeHtml(question.question_text || '')}</div>
        ${['a', 'b', 'c', 'd'].map(option => `
          <label class="option-label">
            <input type="radio" disabled> ${escapeHtml(question[`option_${option}`] || '')}
          </label>
        `).join('')}
      </div>
    `).join('') || emptyState('No questions available');

    modal.classList.add('show');
  } catch (error) {
    showToast(error.message, 'fas fa-exclamation-circle');
  }
}

async function submitTicket() {
  const modal = document.getElementById('ticketModal');
  const selects = modal.querySelectorAll('select');
  const subject = modal.querySelector('input[type="text"]').value.trim();
  const description = modal.querySelector('textarea').value.trim();
  const category = selects[0].value;
  const priority = selects[1].value;

  if (!subject) {
    showToast('Ticket subject is required', 'fas fa-exclamation-circle');
    return;
  }

  try {
    const response = await fetch('/api/tickets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ category, subject, description, priority })
    });
    const result = await response.json();
    if (!response.ok || !result.success) throw new Error(result.message || 'Ticket creation failed');

    closeModal('ticketModal');
    showToast(`Ticket submitted: ${result.ticket.ticket_no}`, 'fas fa-ticket-alt');
    await loadDashboardData();
  } catch (error) {
    showToast(error.message, 'fas fa-exclamation-circle');
  }
}

function setText(id, value) {
  const element = document.getElementById(id);
  if (element) element.textContent = value ?? '';
}

function timeWithinSlot(slotStart, classStart, classEnd) {
  if (!classStart || !classEnd) return false;
  return toMinutes(slotStart) >= toMinutes(classStart) && toMinutes(slotStart) < toMinutes(classEnd);
}

function toMinutes(value) {
  const [hours, minutes] = String(value).split(':').map(Number);
  return hours * 60 + minutes;
}

function getInitials(name) {
  return (name || 'Student')
    .split(' ')
    .filter(Boolean)
    .map(part => part[0])
    .join('')
    .toUpperCase()
    .substring(0, 2);
}

function formatCurrency(value) {
  return 'Rs.' + Number(value || 0).toLocaleString('en-IN');
}

function formatCurrencyCompact(value) {
  const amount = Number(value || 0);
  if (amount >= 100000) return 'Rs.' + (amount / 100000).toFixed(1) + 'L';
  if (amount >= 1000) return 'Rs.' + Math.round(amount / 1000) + 'K';
  return formatCurrency(amount);
}

function formatDate(value) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString('en-IN', {
    year: 'numeric',
    month: 'short',
    day: 'numeric'
  });
}

function avg(values) {
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function ticketBadgeClass(status) {
  if (status === 'Resolved' || status === 'Closed') return 'badge-success';
  if (status === 'In Progress') return 'badge-info';
  if (status === 'Open') return 'badge-warning';
  return 'badge-danger';
}

function quizStatusBadge(status) {
  if (status === 'Completed') return 'badge-success';
  if (status === 'Active') return 'badge-info';
  if (status === 'Upcoming') return 'badge-warning';
  return 'badge-danger';
}

function assignmentStatusBadge(status) {
  if (status === 'Active') return 'badge-info';
  if (status === 'Upcoming') return 'badge-warning';
  if (status === 'Past') return 'badge-danger';
  return 'badge-success';
}

function colorForIndex(index) {
  const colors = [
    { bg: 'rgba(108,99,255,0.15)', fg: 'var(--primary)' },
    { bg: 'rgba(255,101,132,0.15)', fg: 'var(--secondary)' },
    { bg: 'rgba(67,233,123,0.15)', fg: 'var(--accent)' },
    { bg: 'rgba(255,193,7,0.15)', fg: '#FFC107' },
    { bg: 'rgba(52,152,219,0.15)', fg: '#3498DB' }
  ];
  return colors[index % colors.length];
}

function emptyState(message) {
  return `<div style="padding:16px;color:var(--text-muted);font-size:13px;text-align:center">${escapeHtml(message)}</div>`;
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', loadDashboardData);
} else {
  loadDashboardData();
}

window.goToFaceVerification = goToFaceVerification;
window.dismissFacePrompt = dismissFacePrompt;
window.openQuizModal = openQuizModal;
window.submitTicket = submitTicket;
window.getNextAttendanceClassId = getNextAttendanceClassId;
window.getOpenAttendanceClass = getOpenAttendanceClass;
window.getAttendanceWindowMessage = getAttendanceWindowMessage;
window.openDashboardNotification = openDashboardNotification;
window.markDashboardNotificationsRead = markDashboardNotificationsRead;
