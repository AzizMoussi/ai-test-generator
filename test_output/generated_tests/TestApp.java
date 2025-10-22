import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation.Transactional;
import org.example.UserService;
import org.example.UserRepository;
import org.example.User;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Transactional
public class AppIntegrationTest {

    @Autowired
    private UserService userService;

    @Autowired
    private UserRepository userRepository;

    @Test
    void testUserRegistrationAndLogin() {
        // Arrange
        String username = "testuser";
        String password = "password123";

        // Act
        boolean registrationResult = userService.registerUser(username, password);
        boolean loginResult = userService.loginUser(username, password);

        // Assert
        assertTrue(registrationResult, "User registration should succeed.");
        assertTrue(loginResult, "User login should succeed after registration.");

        User retrievedUser = userRepository.findByUsername(username);
        assertNotNull(retrievedUser, "User should be persisted in the repository.");
        assertEquals(username, retrievedUser.getUsername(), "Retrieved username should match.");
    }

    @Test
    void testFailedLoginWithIncorrectPassword() {
        // Arrange
        String username = "testuser2";
        String correctPassword = "password123";
        String incorrectPassword = "wrongpassword";

        // Act
        userService.registerUser(username, correctPassword);
        boolean loginResult = userService.loginUser(username, incorrectPassword);

        // Assert
        assertFalse(loginResult, "Login should fail with incorrect password.");
    }

    @Test
    void testDuplicateUserRegistration() {
        // Arrange
        String username = "testuser3";
        String password = "password123";

        // Act
        userService.registerUser(username, password);
        boolean secondRegistrationResult = userService.registerUser(username, "anotherpassword"); // Attempt to register with same username

        // Assert
        assertFalse(secondRegistrationResult, "Second registration with the same username should fail.");
    }

    @Configuration
    static class TestConfig {
        @Bean
        public UserRepository userRepository() {
            return new UserRepository();
        }

        @Bean
        public UserService userService(UserRepository userRepository) {
            return new UserService(userRepository);
        }
    }
}