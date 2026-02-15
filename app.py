import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_session import Session  # Handles sessions
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate
from models import db, User, Product, Order
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename





app = Flask(__name__)
app.secret_key = 'supersecretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
migrate = Migrate(app, db)

from models import User, Product, Order
with app.app_context():
    db.create_all()



UPLOAD_FOLDER = 'static/uploads'  # Folder to store uploaded images
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER



def allowed_file(filename):
    """Check if the file has a valid extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS



# User Model with Admin Role
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)  # Admin flag

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Float, nullable=False)
    image = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, nullable=True)



class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    status = db.Column(db.String(50), default="Pending")  # Pending, Shipped, Delivered

    user = db.relationship('User', backref='orders')
    product = db.relationship('Product', backref='orders')


@app.route('/admin/add_product', methods=['GET', 'POST'])
@login_required
def add_product():
    if not current_user.is_admin:
        return redirect(url_for('home'))

    if request.method == 'POST':
        name = request.form.get('name')
        price = request.form.get('price')
        description = request.form.get('description')
        image = request.files.get('image')

        # Validate form fields
        if not name or not price or not description or not image:
            flash("All fields are required!", "danger")
            return redirect(request.url)

        try:
            price = float(price)
        except ValueError:
            flash("Invalid price format!", "danger")
            return redirect(request.url)

        # Validate and save image
        if image and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image.save(image_path)
        else:
            flash("Invalid image format! Allowed formats: png, jpg, jpeg, gif", "danger")
            return redirect(request.url)

        # Save product to the database
        new_product = Product(name=name, price=price, image=filename, description=description)
        db.session.add(new_product)
        db.session.commit()
        flash("Product added successfully!", "success")
        return redirect(url_for('admin_dashboard'))

    return render_template('add_product.html')

@app.route('/admin/orders')
@login_required
def manage_orders():
    if not current_user.is_admin:
        return redirect(url_for('home'))

    orders = Order.query.all()
    return render_template('orders.html', orders=orders)



@app.route('/admin/reports')
@login_required
def admin_reports():
    if not current_user.is_admin:
        return redirect(url_for('home'))

    total_sales = db.session.query(db.func.sum(Product.price)).join(Order).scalar() or 0
    total_orders = Order.query.count()
    total_users = User.query.count()

    return render_template('admin_reports.html', total_sales=total_sales, total_orders=total_orders, total_users=total_users)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Admin Panel Route
@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash("Access denied: Admins only!", "danger")
        return redirect(url_for('home'))

    # Get all records
    users = User.query.all()
    products = Product.query.all()
    orders = Order.query.all()

    # Calculate statistics
    total_users = User.query.count()
    total_orders = Order.query.count()
    total_sales = sum(order.total_price for order in orders)

    return render_template(
        'admin.html',
        users=users,
        products=products,
        orders=orders,
        total_users=total_users,
        total_orders=total_orders,
        total_sales=total_sales
    )

# Promote User to Admin
@app.route('/admin/promote/<int:user_id>')
@login_required
def promote_user(user_id):
    if not current_user.is_admin:
        flash("Access denied: Admins only!", "danger")
        return redirect(url_for('home'))

    user = User.query.get(user_id)
    if user:
        user.is_admin = True
        db.session.commit()
        flash(f"{user.username} is now an admin!", "success")
    return redirect(url_for('admin'))  # ✅ Corrected redirect

# Delete User (Admin Only)
@app.route('/delete_user/<int:user_id>')
@login_required
def delete_user(user_id):
    if not current_user.is_admin:
        flash("Access denied: Admins only!", "danger")
        return redirect(url_for('home'))

    user = User.query.get(user_id)
    if user:
        db.session.delete(user)
        db.session.commit()
        flash(f"{user.username} has been deleted!", "info")
    return redirect(url_for('admin'))  # ✅ Corrected redirect

# Sample Products
products_data = [
    {"id": 1, "name": "Smartphone", "price": 699.99, "image": "https://images.pexels.com/photos/607812/pexels-photo-607812.jpeg"},
    {"id": 2, "name": "Laptop Pro", "price": 1299.99, "image": "https://images.pexels.com/photos/18105/pexels-photo.jpg"},
    {"id": 3, "name": "Smartwatch", "price": 249.99, "image": "https://images.pexels.com/photos/267394/pexels-photo-267394.jpeg"},
    {"id": 4, "name": "Headsets", "price": 149.99, "image": "https://images.pexels.com/photos/373945/pexels-photo-373945.jpeg"},
    {"id": 5, "name": "Gaming Console", "price": 499.99, "image": "https://images.pexels.com/photos/1298601/pexels-photo-1298601.jpeg"},
    {"id": 6, "name": "Watch", "price": 349.99, "image": "https://images.pexels.com/photos/267394/pexels-photo-267394.jpeg"},
    {"id": 7, "name": "Smart Home Hub", "price": 199.99, "image": "https://images.pexels.com/photos/325153/pexels-photo-325153.jpeg"},
    {"id": 8, "name": "PC", "price": 99.99, "image": "https://images.pexels.com/photos/1714208/pexels-photo-1714208.jpeg"},
    {"id": 9, "name": "Painting", "price": 129.99, "image": "https://images.pexels.com/photos/374870/pexels-photo-374870.jpeg"},
    {"id": 10, "name": "Ear buds", "price": 179.99, "image": "https://images.pexels.com/photos/3945665/pexels-photo-3945665.jpeg"},
    {"id": 11, "name": "Car Mirror", "price": 299.99, "image": "https://images.pexels.com/photos/1933527/pexels-photo-1933527.jpeg"},
    {"id": 12, "name": "External Hard Drive", "price": 89.99, "image": "https://images.pexels.com/photos/373543/pexels-photo-373543.jpeg"},
    {"id": 13, "name": "Sign Board", "price": 129.99, "image": "https://images.pexels.com/photos/209717/pexels-photo-209717.jpeg"},
    {"id": 14, "name": "Tyres", "price": 199.99, "image": "https://images.pexels.com/photos/280086/pexels-photo-280086.jpeg"},
    {"id": 15, "name": "Fitness Tracker", "price": 79.99, "image": "https://images.pexels.com/photos/267394/pexels-photo-267394.jpeg"},
    {"id": 16, "name": "Crackers", "price": 29.99, "image": "https://images.pexels.com/photos/266404/pexels-photo-266404.jpeg"},
    {"id": 17, "name": "Painting2", "price": 19.99, "image": "https://images.pexels.com/photos/1395955/pexels-photo-1395955.jpeg"},
    {"id": 18, "name": "Gaming Mouse", "price": 89.99, "image": "https://images.pexels.com/photos/3945665/pexels-photo-3945665.jpeg"},
    {"id": 19, "name": "Laptop Stand", "price": 49.99, "image": "https://images.pexels.com/photos/3945683/pexels-photo-3945683.jpeg"},
    {"id": 20, "name": "Yoga Mat", "price": 399.99, "image": "https://images.pexels.com/photos/374694/pexels-photo-374694.jpeg"},
    {"id": 21, "name": "VR View", "price": 249.99, "image": "https://images.pexels.com/photos/532559/pexels-photo-532559.jpeg"},
    {"id": 22, "name": "Cars Retail", "price": 199.99, "image": "https://images.pexels.com/photos/164634/pexels-photo-164634.jpeg"},
    {"id": 23, "name": "Drone", "price": 899.99, "image": "https://images.pexels.com/photos/442587/pexels-photo-442587.jpeg"},
    {"id": 24, "name": "Pizza", "price": 59.99, "image": "https://images.pexels.com/photos/3945866/pexels-photo-3945866.jpeg"},
    {"id": 25, "name": "Wedding Shoot", "price": 299.99, "image": "https://images.pexels.com/photos/374855/pexels-photo-374855.jpeg"},
    {"id": 26, "name": "Vacation", "price": 179.99, "image": "https://images.pexels.com/photos/189296/pexels-photo-189296.jpeg"},
    {"id": 27, "name": "Hotel", "price": 39.99, "image": "https://images.pexels.com/photos/267583/pexels-photo-267583.jpeg"},
    {"id": 28, "name": "Formal Suits", "price": 49.99, "image": "https://images.pexels.com/photos/325876/pexels-photo-325876.jpeg"},
    {"id": 29, "name": "Formal Dress", "price": 19.99, "image": "https://images.pexels.com/photos/298863/pexels-photo-298863.jpeg"},
    {"id": 30, "name": "Dress", "price": 99.9, "image": "/static/uploads/old7.jpg"},
    {"id": 31, "name": "Techno Ring", "price": 99.99, "image": "/static/uploads/ring.jpg"},
    {"id": 32, "name": "Button", "price": 29.99, "image": "/static/uploads/button.jpg"},

]

@app.route('/search', methods=['GET'])
def search():
    query = request.args.get('q', '').strip().lower()
    if not query:
        return redirect(url_for('products'))
    filtered_products = [p for p in products_data if query in p["name"].lower()]
    return render_template('products.html', products=filtered_products, query=query)



@app.route('/')
def home():
    return render_template('index.html', products=products_data[:6])

@app.route('/cart')
@login_required
def cart_page():
    cart = session.get('cart', [])
    print("Cart contents in session:", cart)  # Debugging
    total_price = sum(item['price'] * item['quantity'] for item in cart)
    return render_template('cart.html', cart=cart, total=total_price)

@app.route('/products')
def products():
    # Fetch products and render template
    return render_template('products.html', products=products_data)



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'danger')
            return redirect(url_for('register'))

        new_user = User(username=username, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash('Login successful!', 'success')

            # Redirect admins to admin panel
            if user.is_admin:
                return redirect(url_for('admin_dashboard'))  # ✅ Corrected redirect
            return redirect(url_for('home'))
        else:
            flash('Invalid email or password!', 'danger')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully!', 'info')
    return redirect(url_for('home'))

@app.route('/remove_from_cart/<int:product_id>', methods=['POST'])
@login_required
def remove_from_cart(product_id):
    cart = session.get('cart', [])

    # Remove the product with the matching ID
    cart = [item for item in cart if item["id"] != product_id]

    # Update session
    session['cart'] = cart
    session.modified = True

    flash('Item removed from cart!', 'info')

    return redirect(url_for('cart_page'))

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        address = request.form.get('address')
        card = request.form.get('card')
        expiry = request.form.get('expiry')
        cvv = request.form.get('cvv')

        # ✅ Validate all fields
        if not all([name, email, address, card, expiry, cvv]):
            flash("⚠️ Please fill in all payment details correctly.", "danger")
            return redirect(url_for('checkout'))

        # ✅ Check if cart exists
        cart = session.get('cart', [])
        if not cart:
            flash("🛒 Your cart is empty!", "warning")
            return redirect(url_for('cart_page'))

        total_price = sum(item["price"] for item in cart)  # Calculate total

        # ✅ Save order in database
        for item in cart:
            new_order = Order(
                user_id=current_user.id,
                product_id=item["id"],
                quantity=item.get("quantity", 1),  # Default to 1 if missing
                total_price=item["price"] * item.get("quantity", 1),
                status="Pending"
            )
            db.session.add(new_order)

        db.session.commit()

        # ✅ Clear cart after successful checkout
        session['cart'] = []
        session.modified = True
        flash(f"🎉 Order placed successfully! Total: ${total_price:.2f}. Thank you for shopping!", "success")
        return redirect(url_for('orders_page'))

    return render_template('checkout.html')

@app.route('/orders')
def orders_page():
    cart = session.get("cart", [])

    # Debugging: Print cart data to see if "quantity" exists
    print("Cart contents:", cart)

    # Ensure all items have a "quantity" key
    for item in cart:
        if "quantity" not in item:
            item["quantity"] = 1  # Default to 1 if missing

    # Calculate total amount safely
    total_amount = sum(item.get("price", 0) * item.get("quantity", 1) for item in cart)

    return render_template("orders.html", cart=cart, total_amount=total_amount)

@app.route('/process_checkout', methods=['POST'])
def process_checkout():
    # Get form data
    name = request.form.get('name')
    email = request.form.get('email')
    address = request.form.get('address')
    card = request.form.get('card')
    expiry = request.form.get('expiry')
    cvv = request.form.get('cvv')

    # Process order (this is where you add order saving logic)
    print(f"Order received: {name}, {email}, {address}, {card}, {expiry}, {cvv}")

    # Redirect to a confirmation page
    return redirect(url_for('orders_page'))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    """Handles adding a product to the shopping cart."""

    print(f"🛒 Received request to add product_id: {product_id}")  # Debugging

    # Ensure session is initialized
    session.setdefault('cart', [])

    # Fetch product from the database
    product = Product.query.get(product_id)
    if not product:
        print("⚠️ Product query returned None")  # Debugging
        flash("Product not found!", "danger")
        return redirect(url_for('products'))

    # Retrieve cart from session
    cart = session['cart']

    # Check if product is already in cart
    for item in cart:
        if item["id"] == product.id:
            item["quantity"] += 1  # Increase quantity
            break
    else:
        cart.append({
            "id": product.id,
            "name": product.name,
            "price": float(product.price),
            "quantity": 1
        })

    # Save cart in session
    session['cart'] = cart
    session.modified = True  # Ensure session updates

    print("✅ Cart contents after adding:", session['cart'])  # Debugging
    flash(f"✔ {product.name} added to cart!", "success")

    return redirect(url_for('cart_page'))

@app.route('/update_cart', methods=['POST'])
def update_cart():
    # Your update cart logic here
    pass

@app.route('/admin/delete_product/<int:product_id>', methods=['GET','POST'])
@login_required
def delete_product(product_id):
    if not current_user.is_admin:
        flash("❌ Unauthorized action.", "danger")
        return redirect(url_for('home'))

    product = Product.query.get_or_404(product_id)

    try:
        # Remove image file if it exists
        if product.image:
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], product.image)
            if os.path.exists(image_path):
                os.remove(image_path)

        db.session.delete(product)
        db.session.commit()
        flash("✅ Product deleted successfully!", "success")
    except Exception as e:
        db.session.rollback()
        flash("❌ Error deleting product. Try again.", "danger")
        app.logger.error(f"Error deleting product {product_id}: {str(e)}")

    return redirect(url_for('admin'))  # Redirect to admin panel



@app.route('/admin/update_order/<int:order_id>/<string:new_status>')
@login_required
def update_order_status(order_id, new_status):
    if not current_user.is_admin:
        return redirect(url_for('home'))

    order = Order.query.get(order_id)
    if order:
        order.status = new_status
        db.session.commit()
        flash(f"Order {order.id} updated to {new_status}", "success")

    return redirect(url_for('manage_orders'))




@app.route('/admin/dashboard')
@login_required
def admin_dashboard_view():  # Use a unique name
    if not current_user.is_admin:
        return redirect(url_for('home'))

    total_users = User.query.count()
    total_orders = Order.query.count()
    total_sales = db.session.query(db.func.coalesce(db.func.sum(Order.total_price), 0)).scalar()

    users = User.query.all()
    products = Product.query.all()
    orders = Order.query.options(db.joinedload(Order.user), db.joinedload(Order.product)).all()

    return render_template('admin.html',
                           total_users=total_users,
                           total_orders=total_orders,
                           total_sales=total_sales,
                           users=users,
                           products=products,
                           orders=orders)











@app.route('/admin/place_order', methods=['POST'])
@login_required
def place_order():
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))

    product = Product.query.get(product_id)
    if not product:
        flash("Product not found!", "danger")
        return redirect(url_for('home'))

    total_price = product.price * quantity
    new_order = Order(user_id=current_user.id, product_id=product.id, quantity=quantity, total_price=total_price, status="Pending")

    db.session.add(new_order)
    db.session.commit()

    flash("Your order has been successfully placed!", "success")
    return redirect(url_for('order_confirmation'))  # Redirect to an order confirmation page

@app.route('/delete_order/<int:order_id>', methods=['POST'])
def delete_order(order_id):
    order = Order.query.get(order_id)
    if order:
        db.session.delete(order)
        db.session.commit()
    return redirect(url_for('admin_dashboard'))



if __name__ == '__main__':
    app.run(host="127.0.0.1", port=8080, debug=True)
    with app.app_context():
        db.create_all()
    app.run(debug=True)