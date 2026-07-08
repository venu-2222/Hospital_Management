/* ---------------------------------------------------------------------
   Doctor search + department filter (instant, no page reload)
--------------------------------------------------------------------- */
function initDoctorSearch(searchUrl) {
    const searchInput = document.getElementById('doctorSearch');
    const departmentFilter = document.getElementById('departmentFilter');
    const resultsContainer = document.getElementById('doctorResults');
    if (!searchInput || !resultsContainer) return;

    let debounceTimer;

    function renderDoctors(doctors) {
        if (!doctors.length) {
            resultsContainer.innerHTML = '<p class="text-muted">No doctors found.</p>';
            return;
        }
        resultsContainer.innerHTML = doctors.map(function (d) {
            return (
                '<div class="col-md-4 doctor-card">' +
                '<div class="card h-100 shadow-sm"><div class="card-body">' +
                '<h5 class="card-title">Dr. ' + d.name + '</h5>' +
                '<span class="badge bg-primary mb-2">' + d.department + '</span>' +
                '<p class="card-text text-muted">' + d.specialization + '</p>' +
                '<p class="mb-1"><strong>Fee:</strong> \u20B9' + d.fee + '</p>' +
                '<p class="mb-3"><strong>Available:</strong> ' + d.days + '</p>' +
                '<a href="/appointments/book/' + d.id + '/" class="btn btn-primary w-100">Book Appointment</a>' +
                '</div></div></div>'
            );
        }).join('');
    }

    function fetchDoctors() {
        const params = new URLSearchParams({
            q: searchInput.value,
            department: departmentFilter ? departmentFilter.value : ''
        });
        fetch(searchUrl + '?' + params.toString())
            .then(function (res) { return res.json(); })
            .then(function (data) { renderDoctors(data.doctors); })
            .catch(function (err) { console.error('Doctor search failed:', err); });
    }

    searchInput.addEventListener('input', function () {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(fetchDoctors, 250);
    });

    if (departmentFilter) {
        departmentFilter.addEventListener('change', fetchDoctors);
    }
}

/* ---------------------------------------------------------------------
   Appointment time-slot selector.
   Only ever renders slots the backend says are free for that doctor +
   date (derived from the doctor's working-hours schedule minus anything
   already booked). An occupied slot is never sent down, so it simply
   never appears as an option -- nothing to "grey out" client-side.
--------------------------------------------------------------------- */
function formatSlotLabel(slot) {
    // "09:00-10:00" -> "9:00 AM - 10:00 AM"
    function to12h(t) {
        const [h, m] = t.split(':').map(Number);
        const period = h >= 12 ? 'PM' : 'AM';
        const hour12 = h % 12 === 0 ? 12 : h % 12;
        return hour12 + ':' + String(m).padStart(2, '0') + ' ' + period;
    }
    const [start, end] = slot.split('-');
    return to12h(start) + ' - ' + to12h(end);
}

function initSlotSelector(config) {
    const doctorField = document.getElementById(config.doctorFieldId);
    const dateField = document.getElementById(config.dateFieldId);
    const timeSlotField = document.getElementById(config.timeSlotFieldId);
    const slotSelector = document.getElementById('slotSelector');
    const slotHint = document.getElementById('slotHint');
    if (!doctorField || !dateField || !timeSlotField || !slotSelector) return;

    let preselectedSlot = timeSlotField.value || null;

    function renderMessage(text) {
        slotSelector.innerHTML = '<p class="text-muted mb-0">' + text + '</p>';
    }

    function renderSlots(availableSlots, hasSchedule) {
        const toPreselect = preselectedSlot;
        preselectedSlot = null;
        timeSlotField.value = '';

        if (!hasSchedule) {
            renderMessage('This doctor has no working hours set for the selected day. Please choose a different date.');
            return;
        }
        if (!availableSlots.length) {
            renderMessage('No slots left for this doctor on the selected date \u2014 fully booked. Please choose another date.');
            return;
        }

        slotSelector.innerHTML = '';
        availableSlots.forEach(function (slot) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'btn btn-outline-primary slot-btn';
            btn.dataset.slot = slot;
            btn.textContent = formatSlotLabel(slot);
            if (slot === toPreselect) {
                btn.classList.add('slot-selected');
                timeSlotField.value = slot;
            }
            btn.addEventListener('click', function () {
                slotSelector.querySelectorAll('.slot-btn').forEach(function (b) {
                    b.classList.remove('slot-selected');
                });
                btn.classList.add('slot-selected');
                timeSlotField.value = slot;
            });
            slotSelector.appendChild(btn);
        });
    }

    function refreshAvailableSlots() {
        const doctorId = doctorField.value;
        const date = dateField.value;

        if (!doctorId || !date) {
            renderMessage('Select a doctor and date to see available slots.');
            timeSlotField.value = '';
            return;
        }

        renderMessage('Loading available slots...');

        const params = new URLSearchParams({ doctor_id: doctorId, date: date });
        fetch(config.availableSlotsUrl + '?' + params.toString())
            .then(function (res) { return res.json(); })
            .then(function (data) {
                renderSlots(data.available_slots || [], data.has_schedule);
            })
            .catch(function (err) {
                console.error('Could not load available slots:', err);
                renderMessage('Could not load slots right now. Please try again.');
            });
    }

    doctorField.addEventListener('change', refreshAvailableSlots);
    dateField.addEventListener('change', refreshAvailableSlots);

    // If the doctor was pre-selected (e.g. booking from a doctor's card) or a
    // date is already filled in (e.g. after a validation error re-render), load slots immediately.
    if (doctorField.value || dateField.value) {
        refreshAvailableSlots();
    }
}
