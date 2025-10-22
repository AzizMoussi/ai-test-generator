import org.example.Repository.UserRepository;
import org.example.Service.UserService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Transactional
public class UserServiceIntegrationTest {

    @Autowired
    private UserRepository userRepository;

    private UserService userService;

    @BeforeEach
    void setUp() {
        userService = new UserService(userRepository);
    }

    @AfterEach
    void tearDown() {
        // Clean up the database after each test
        userRepository.deleteAll();
    }

    @Test
    void register_new_user_success() {
        String email = "test@example.com";
        String password = "password123";
        String result = userService.register(email, password);
        assertEquals("Registered successfully", result);
        assertTrue(userRepository.exists(email));
    }

    @Test
    void register_existing_user_failure() {
        String email = "test@example.com";
        String password = "password123";
        userRepository.save(email, password);
        String result = userService.register(email, password);
        assertEquals("User already exists", result);
    }

    @Test
    void login_success() {
        String email = "test@example.com";
        String password = "password123";
        userRepository.save(email, password);
        String result = userService.login(email, password);
        assertEquals("Login successful", result);
    }

    @Test
    void login_user_not_found() {
        String email = "test@example.com";
        String password = "password123";
        String result = userService.login(email, password);
        assertEquals("User not found", result);
    }

    @Test
    void login_invalid_password() {
        String email = "test@example.com";
        String password = "password123";
        userRepository.save(email, password);
        String result = userService.login(email, "wrongpassword");
        assertEquals("Invalid password", result);
    }
}