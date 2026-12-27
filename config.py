import os

baseDir = os.path.dirname(os.path.abspath(__file__))
dbPath = os.path.join(baseDir, 'library.db')

secretKey = os.environ.get('SECRET_KEY', 'dev-secret-change-in-production') # Set a default secret key for development

#Library Variables
loanDays = 14 # Number of days a book can be loaned ; default is 14 days
renewalDays = 7 # Number of days a book can be renewed ; default is 7 days
maxRenewals = 2 # Maximum number of times a book can be renewed ; default is 2 times
maxBorrowLimit = 3 # Maximum number of books a user can borrow at a time ; default is 3 books
finePerDay = 0.50

