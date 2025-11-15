from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from datetime import datetime
from sqlalchemy import MetaData
from io import BytesIO
from weasyprint import HTML
from flask import send_file, make_response

# This 'flask_booking' matches the folder name
app = Flask(__name__, instance_relative_config=True)

# Add configuration
app.config['SECRET_KEY'] = 'your_very_secret_key_change_this_later'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bookings.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# This dictionary tells SQLAlchemy how to auto-name constraints
naming_convention = {
    "ix": 'ix_%(column_0_label)s',
    "uq": 'uq_%(table_name)s_%(column_0_name)s',
    "ck": 'ck_%(table_name)s_%(constraint_name)s',
    "fk": 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    "pk": 'pk_%(table_name)s'
}

# INITIALIZE THE DATABASE WITH THE FIX
db = SQLAlchemy(app, metadata=MetaData(naming_convention=naming_convention))

# We set 'render_as_batch=True' to make it SQLite-friendly
migrate = Migrate(app, db, render_as_batch=True)


# DEFINE THE BOOKING MODEL
class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    guest_name = db.Column(db.String(100), nullable=False)
    contact_number = db.Column(db.String(20), nullable=False)
    email_address = db.Column(db.String(100), nullable=True)
    guests_adult = db.Column(db.Integer, nullable=False, default=1)
    guests_child = db.Column(db.Integer, nullable=False, default=0)
    
    check_in_date = db.Column(db.Date, nullable=False)
    check_out_date = db.Column(db.Date, nullable=False)
    
    booking_type = db.Column(db.String(50), nullable=False, default='Walk-in')
    room_type = db.Column(db.String(100), nullable=False)
    num_rooms = db.Column(db.Integer, nullable=False, default=1)
    special_requests = db.Column(db.Text, nullable=True)
    booking_status = db.Column(db.String(50), nullable=False, default='Pending')
    
    # We will generate the ref_number based on the 'id'
    # so we can remove it from the model fields that we fill in the form
    # We'll handle this in the template: "BKNG-{{ booking.id }}"
    # Let's remove the ref_number column to keep it simple
    # Oh wait, we already defined it. Let's just update it after commit.

    # We'll remove ref_number from the model for now to simplify.
    # We can just use the ID.
    # ... actually, let's keep it, but we need to generate it.

    # Let's re-add the ref_number.
    ref_number = db.Column(db.String(50), unique=True, nullable=True)


    def __repr__(self):
        return f"<Booking {self.ref_number}: {self.guest_name}>"


# --- ROUTES ---

# This route is now a redirect
@app.route('/new-booking')
def new_booking_form():
    # Redirect to the main list page
    return redirect(url_for('booking_list'))


# This is now our MAIN page for Create and Read
@app.route('/booking-list', methods=['GET', 'POST'])
def booking_list():
    # Handle the form submission (CREATE)
    if request.method == 'POST':
        # 1. Get data from the form
        guest_name = request.form.get('guest_name')
        contact_number = request.form.get('contact_number')
        email_address = request.form.get('email_address')
        guests_adult = request.form.get('guests_adult', type=int)
        guests_child = request.form.get('guests_child', type=int)
        
        # Convert date strings from form ('YYYY-MM-DD') to Python date objects
        check_in_date = datetime.strptime(request.form.get('check_in_date'), '%Y-%m-%d').date()
        check_out_date = datetime.strptime(request.form.get('check_out_date'), '%Y-%m-%d').date()
        
        booking_type = request.form.get('booking_type')
        room_type = request.form.get('room_type')
        num_rooms = request.form.get('num_rooms', type=int)
        special_requests = request.form.get('special_requests')
        booking_status = request.form.get('booking_status')

        # 2. Create a new Booking object
        new_booking = Booking(
            guest_name=guest_name,
            contact_number=contact_number,
            email_address=email_address,
            guests_adult=guests_adult,
            guests_child=guests_child,
            check_in_date=check_in_date,
            check_out_date=check_out_date,
            booking_type=booking_type,
            room_type=room_type,
            num_rooms=num_rooms,
            special_requests=special_requests,
            booking_status=booking_status
        )

        try:
            # 3. Add to database and save (this will work now)
            db.session.add(new_booking)
            db.session.commit()
            
            # 4. Now that it's saved, it has an ID. Let's create the ref_number.
            new_booking.ref_number = f"BKNG-{new_booking.id:04d}"
            # 5. Commit the change
            db.session.commit()

            # 6. Flash a success message
            flash('New booking created successfully!', 'success')
        
        except Exception as e:
            db.session.rollback() # Rollback changes if an error occurs
            flash(f'Error creating booking: {e}', 'danger')

        # 6. Redirect back to the booking list page
        return redirect(url_for('booking_list'))

    # Handle displaying the page (READ)
    # This code runs for a 'GET' request
    else:
        # Query the database for all bookings, show newest first
        all_bookings = Booking.query.order_by(Booking.id.desc()).all()
        # Pass the list of bookings to the template
        return render_template('list.html', bookings=all_bookings)

@app.route('/edit/<int:booking_id>', methods=['GET', 'POST'])
def edit_booking(booking_id):
    # 1. Find the booking by its ID, or return a 404 error
    booking_to_edit = Booking.query.get_or_404(booking_id)

    # Handle the form submission
    if request.method == 'POST':
        # 2. Update the object's fields from the form data
        booking_to_edit.guest_name = request.form.get('guest_name')
        booking_to_edit.contact_number = request.form.get('contact_number')
        booking_to_edit.email_address = request.form.get('email_address')
        booking_to_edit.guests_adult = request.form.get('guests_adult', type=int)
        booking_to_edit.guests_child = request.form.get('guests_child', type=int)
        
        booking_to_edit.check_in_date = datetime.strptime(request.form.get('check_in_date'), '%Y-%m-%d').date()
        booking_to_edit.check_out_date = datetime.strptime(request.form.get('check_out_date'), '%Y-%m-%d').date()
        
        booking_to_edit.booking_type = request.form.get('booking_type')
        booking_to_edit.room_type = request.form.get('room_type')
        booking_to_edit.num_rooms = request.form.get('num_rooms', type=int)
        booking_to_edit.special_requests = request.form.get('special_requests')
        booking_to_edit.booking_status = request.form.get('booking_status')

        try:
            # 3. Commit the changes to the database
            db.session.commit()
            flash('Booking updated successfully!', 'success')
            # 4. Redirect back to the main list
            return redirect(url_for('booking_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating booking: {e}', 'danger')
            # If error, redirect back to the edit page
            return redirect(url_for('edit_booking', booking_id=booking_id))

    # Handle just showing the form
    else:
        # 3. Render the edit template, passing in the booking data
        #    This is what pre-fills the form
        return render_template('edit_booking.html', booking=booking_to_edit)

@app.route('/delete/<int:booking_id>', methods=['POST'])
def delete_booking(booking_id):
    # 1. Find the booking by its ID. 
    #    get_or_404 is a great helper that returns the object or a 404 error
    booking_to_delete = Booking.query.get_or_404(booking_id)

    try:
        # 2. Delete it from the database
        db.session.delete(booking_to_delete)
        db.session.commit()
        flash('Booking deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting booking: {e}', 'danger')
    
    # 3. Redirect back to the main list
    return redirect(url_for('booking_list'))

# --- UPDATED ROUTE FOR PRINT REPORT ---
@app.route('/report')
def booking_report():
    # 1. Get all bookings from the database
    all_bookings = Booking.query.order_by(Booking.id.asc()).all()
    
    # 2. Get the total count
    total = len(all_bookings)
    
    # 3. Get the current date and format it
    generated_on = datetime.now().strftime("%Y-%m-%d %I:%M %p")
    
    # 4. Render the report template, passing in the new data
    return render_template(
        'report.html', 
        bookings=all_bookings, 
        total_bookings=total, 
        generated_on=generated_on
    )

@app.route('/report/download')
def report_download():
    # 1. Get all the data, just like in the other report route
    all_bookings = Booking.query.order_by(Booking.id.asc()).all()
    total = len(all_bookings)
    generated_on = datetime.now().strftime("%Y-%m-%d %I:%M %p")

    # 2. Render our report.html template into a string
    rendered_html = render_template(
        'report.html', 
        bookings=all_bookings, 
        total_bookings=total, 
        generated_on=generated_on
    )
    
    # 3. Create the PDF 
    pdf_file = BytesIO()
    HTML(string=rendered_html).write_pdf(pdf_file)
    pdf_file.seek(0) # Go to the beginning of the file in memory
    
    # 4. Send the file to the user as an attachment
    return send_file(
        pdf_file, 
        mimetype='application/pdf', 
        as_attachment=True,  # This makes it a download
        download_name='booking_report.pdf'
    )

@app.route('/')
def home():
    return render_template('home.html')


if __name__ == '__main__':
    app.run(debug=True)